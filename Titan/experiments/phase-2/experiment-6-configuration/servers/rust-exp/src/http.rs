
use std::collections::HashMap;
use std::io::{self, BufRead, Read};

// HTTP parser limits
pub const MAX_LINE_SIZE: usize = 4 * 1024;
pub const MAX_HEADER_BYTES: usize = 16 * 1024;
pub const MAX_BODY_SIZE: usize = 1024 * 1024;

// Parsed HTTP request
pub struct HttpRequest {
    pub method: String,
    pub path: String,
    pub version: String,
    pub headers: HashMap<String, String>,
    pub body: Vec<u8>,
}

// Read one CRLF-terminated line with a strict size limit.
fn read_crlf_line<R: BufRead>(
    reader: &mut R,
    max_size: usize,
) -> io::Result<String> {
    let mut line = Vec::new();

    loop {
        let (bytes_to_consume, found_newline) = {
            let available = reader.fill_buf()?;

            if available.is_empty() {
                return Err(io::Error::new(
                    io::ErrorKind::UnexpectedEof,
                    "unexpected EOF while reading line",
                ));
            }

            let newline_position =
                available.iter().position(|&byte| byte == b'\n');

            let count = match newline_position {
                Some(position) => position + 1,
                None => available.len(),
            };

            if line.len() + count > max_size + 2 {
                return Err(io::Error::new(
                    io::ErrorKind::InvalidData,
                    "line too large",
                ));
            }

            line.extend_from_slice(&available[..count]);

            (count, newline_position.is_some())
        };

        reader.consume(bytes_to_consume);

        if found_newline {
            break;
        }
    }

    if line.len() < 2 || !line.ends_with(b"\r\n") {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "invalid CRLF line ending",
        ));
    }

    line.truncate(line.len() - 2);

    String::from_utf8(line).map_err(|_| {
        io::Error::new(
            io::ErrorKind::InvalidData,
            "invalid UTF-8 in HTTP line",
        )
    })
}

// Parse an HTTP request from a buffered TCP stream.
pub fn read_request<R: BufRead>(
    reader: &mut R,
) -> io::Result<HttpRequest> {
    // 1. Request line
    let request_line = read_crlf_line(reader, MAX_LINE_SIZE)?;

    let parts: Vec<&str> =
        request_line.split_whitespace().collect();

    if parts.len() != 3 {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "malformed request line",
        ));
    }

    let version = parts[2];

    if version != "HTTP/1.0" && version != "HTTP/1.1" {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "unsupported HTTP version",
        ));
    }

    let mut request = HttpRequest {
        method: parts[0].to_string(),
        path: parts[1].to_string(),
        version: version.to_string(),
        headers: HashMap::new(),
        body: Vec::new(),
    };

    // 2. Headers
    let mut total_header_bytes = 0;

    loop {
        let line = read_crlf_line(reader, MAX_LINE_SIZE)?;

        total_header_bytes += line.len() + 2;

        if total_header_bytes > MAX_HEADER_BYTES {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "headers too large",
            ));
        }

        // Empty line marks the end of headers.
        if line.is_empty() {
            break;
        }

        let (key, value) = line.split_once(':').ok_or_else(|| {
            io::Error::new(
                io::ErrorKind::InvalidData,
                "malformed header",
            )
        })?;

        let key = key.trim().to_ascii_lowercase();
        let value = value.trim().to_string();

        if key.is_empty() {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "empty header name",
            ));
        }

        // Reject duplicate Content-Length to avoid ambiguous framing.
        if key == "content-length"
            && request.headers.contains_key(&key)
        {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "duplicate content-length",
            ));
        }

        request.headers.insert(key, value);
    }

    // 3. Transfer-Encoding is not supported by this implementation.
    if request.headers.contains_key("transfer-encoding") {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "transfer encoding unsupported",
        ));
    }

    // 4. Content-Length
    let content_length = match request.headers.get("content-length") {
        Some(value) => value.parse::<usize>().map_err(|_| {
            io::Error::new(
                io::ErrorKind::InvalidData,
                "invalid content length",
            )
        })?,
        None => 0,
    };

    if content_length > MAX_BODY_SIZE {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "body too large",
        ));
    }

    // 5. Read exactly the declared body length.
    request.body.resize(content_length, 0);

    if content_length > 0 {
        reader.read_exact(&mut request.body)?;
    }

    Ok(request)
}

// HTTP response representation.
pub struct HttpResponse {
    pub status_code: u16,
    pub reason: &'static str,
    pub content_type: &'static str,
    pub body: Vec<u8>,
}

impl HttpResponse {
    pub fn new(
        status_code: u16,
        reason: &'static str,
        body: impl Into<Vec<u8>>,
    ) -> Self {
        Self {
            status_code,
            reason,
            content_type: "text/plain",
            body: body.into(),
        }
    }

    // Convert the response into bytes ready for TCP transmission.
    pub fn serialize(&self) -> Vec<u8> {
        let headers = format!(
            "HTTP/1.1 {} {}\r\n\
             Content-Type: {}\r\n\
             Content-Length: {}\r\n\
             Connection: close\r\n\
             \r\n",
            self.status_code,
            self.reason,
            self.content_type,
            self.body.len(),
        );

        let mut response = headers.into_bytes();
        response.extend_from_slice(&self.body);

        response
    }
}

// Map parsing errors to HTTP responses.
pub fn error_response(error: &io::Error) -> HttpResponse {
    match error.kind() {
        io::ErrorKind::InvalidData => {
            HttpResponse::new(
                400,
                "Bad Request",
                b"Bad Request\n".to_vec(),
            )
        }

        io::ErrorKind::UnexpectedEof => {
            HttpResponse::new(
                400,
                "Bad Request",
                b"Incomplete Request\n".to_vec(),
            )
        }

        io::ErrorKind::TimedOut | io::ErrorKind::WouldBlock => {
            HttpResponse::new(
                408,
                "Request Timeout",
                b"Request Timeout\n".to_vec(),
            )
        }

        _ => {
            HttpResponse::new(
                500,
                "Internal Server Error",
                b"Internal Server Error\n".to_vec(),
            )
        }
    }
}

// Parser and response tests.
#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Cursor;

    #[test]
    fn parses_basic_request() {
        let input =
            b"GET /hello HTTP/1.1\r\nHost: localhost\r\n\r\n";

        let mut reader = Cursor::new(input);
        let request = read_request(&mut reader).unwrap();

        assert_eq!(request.method, "GET");
        assert_eq!(request.path, "/hello");
        assert_eq!(request.version, "HTTP/1.1");
        assert_eq!(
            request.headers.get("host").unwrap(),
            "localhost"
        );
    }

    #[test]
    fn parses_request_body() {
        let input =
            b"POST /data HTTP/1.1\r\nContent-Length: 5\r\n\r\nHello";

        let mut reader = Cursor::new(input);
        let request = read_request(&mut reader).unwrap();

        assert_eq!(request.body, b"Hello");
    }

    #[test]
    fn rejects_invalid_version() {
        let input = b"GET /hello HTTP/2.0\r\n\r\n";
        let mut reader = Cursor::new(input);

        assert!(read_request(&mut reader).is_err());
    }

    #[test]
    fn rejects_transfer_encoding() {
        let input =
            b"POST /data HTTP/1.1\r\nTransfer-Encoding: chunked\r\n\r\n";

        let mut reader = Cursor::new(input);

        assert!(read_request(&mut reader).is_err());
    }

    #[test]
    fn rejects_invalid_content_length() {
        let input =
            b"POST /data HTTP/1.1\r\nContent-Length: abc\r\n\r\n";

        let mut reader = Cursor::new(input);

        assert!(read_request(&mut reader).is_err());
    }

    #[test]
    fn rejects_duplicate_content_length() {
        let input =
            b"POST /data HTTP/1.1\r\nContent-Length: 5\r\nContent-Length: 10\r\n\r\n";

        let mut reader = Cursor::new(input);

        assert!(read_request(&mut reader).is_err());
    }

    #[test]
    fn rejects_lf_without_cr() {
        let input = b"GET /hello HTTP/1.1\n\n";
        let mut reader = Cursor::new(input);

        assert!(read_request(&mut reader).is_err());
    }

    #[test]
    fn rejects_oversized_body() {
        let input =
            b"POST /data HTTP/1.1\r\nContent-Length: 1048577\r\n\r\n";

        let mut reader = Cursor::new(input);

        assert!(read_request(&mut reader).is_err());
    }

    #[test]
    fn serializes_response() {
        let response = HttpResponse::new(
            200,
            "OK",
            b"Hello".to_vec(),
        );

        let bytes = response.serialize();
        let text = String::from_utf8(bytes).unwrap();

        assert!(text.contains("HTTP/1.1 200 OK\r\n"));
        assert!(text.contains("Content-Length: 5\r\n"));
        assert!(text.ends_with("\r\n\r\nHello"));
    }
}
