
package main


import (
	"flag"
	"fmt"
	"io"
	"net/http"
	"sort"
	"sync"
	"sync/atomic"
	"time"
)

func percentile(values []int64, p float64) float64 {
	if len(values) == 0 {
		return 0
	}
	index := int(float64(len(values)-1) * p)
	return float64(values[index]) / 1e6
}

func main() {
	url := flag.String("url", "http://localhost:8081/fast", "Target URL")
	total := flag.Int("n", 10000, "Total requests")
	concurrency := flag.Int("c", 100, "Concurrent workers")
	flag.Parse()

	if *total <= 0 || *concurrency <= 0 {
		fmt.Println("Requests and concurrency must be positive")
		return
	}

	transport := &http.Transport{
		MaxConnsPerHost:     *concurrency,
		MaxIdleConnsPerHost: *concurrency,
	}
	defer transport.CloseIdleConnections()

	client := &http.Client{
		Transport: transport,
		Timeout:   10 * time.Second,
	}

	jobs := make(chan struct{})
	results := make(chan []int64, *concurrency)

	var successful atomic.Int64
	var failed atomic.Int64
	var wg sync.WaitGroup

	start := time.Now()

	for i := 0; i < *concurrency; i++ {
		wg.Add(1)

		go func() {
			defer wg.Done()

			var latencies []int64

			for range jobs {
				requestStart := time.Now()

				resp, err := client.Get(*url)
				if err != nil {
					failed.Add(1)
					continue
				}

				_, readErr := io.Copy(io.Discard, resp.Body)
				closeErr := resp.Body.Close()

				elapsed := time.Since(requestStart).Nanoseconds()

				if readErr != nil || closeErr != nil || resp.StatusCode != http.StatusOK {
					failed.Add(1)
					continue
				}

				successful.Add(1)
				latencies = append(latencies, elapsed)
			}

			results <- latencies
		}()
	}

	go func() {
		for i := 0; i < *total; i++ {
			jobs <- struct{}{}
		}
		close(jobs)
	}()

	wg.Wait()
	close(results)

	duration := time.Since(start)

	var allLatencies []int64
	for batch := range results {
		allLatencies = append(allLatencies, batch...)
	}

	sort.Slice(allLatencies, func(i, j int) bool {
		return allLatencies[i] < allLatencies[j]
	})

	fmt.Println("\n========== TITAN BENCHMARK ==========")
	fmt.Printf("URL:         %s\n", *url)
	fmt.Printf("Requests:    %d\n", *total)
	fmt.Printf("Concurrency: %d\n", *concurrency)
	fmt.Printf("Successful:  %d\n", successful.Load())
	fmt.Printf("Failed:      %d\n", failed.Load())
	fmt.Printf("Duration:    %s\n", duration)
	fmt.Printf("Throughput:  %.2f req/s\n",
		float64(successful.Load())/duration.Seconds())

	fmt.Println("\nLatency (milliseconds)")
	fmt.Printf("Average: %.3f ms\n", average(allLatencies))
	fmt.Printf("p50:     %.3f ms\n", percentile(allLatencies, 0.50))
	fmt.Printf("p95:     %.3f ms\n", percentile(allLatencies, 0.95))
	fmt.Printf("p99:     %.3f ms\n", percentile(allLatencies, 0.99))
	fmt.Println("=====================================")
}

func average(values []int64) float64 {
	if len(values) == 0 {
		return 0
	}

	var total int64
	for _, value := range values {
		total += value
	}

	return float64(total) / float64(len(values)) / 1e6
}
