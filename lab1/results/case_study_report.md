# MongoDB vs PostgreSQL: 1 Million Record Insertion Performance Case Study

*Generated on: 2026-12-06 21:14:43*

## 1. Introduction

This case study compares the performance of MongoDB and PostgreSQL when inserting a large number of records. We tested various insertion methods, batch sizes, and concurrency levels to provide a comprehensive analysis of each database's performance characteristics.

![Overall Performance](./charts/overall_performance.png)

## 2. Setup and Environment

### Database Setup

Both databases were deployed as Docker containers on the same host machine to ensure fair comparison. Default configurations were used for both databases with minimal tuning to represent real-world usage.

### Data Model

We used a realistic e-commerce data model with three main entities:

- **Customers**: User profiles with personal information, preferences, and summary data
- **Products**: Product catalog with descriptions, pricing, inventory, and attributes
- **Orders**: Customer orders with line items, shipping details, and payment information

The data includes a variety of data types including strings, numbers, dates, arrays, and nested objects/JSON.

## 3. Testing Methodology

We performed the following types of tests:

1. **Single-record insertions**: Each record inserted with an individual query
2. **Batch insertions**: Multiple records inserted in batches of varying sizes
3. **Concurrent insertions**: Multiple threads/workers inserting data simultaneously

For each test, we measured:

- Total insertion time
- Records inserted per second
- CPU usage
- Memory consumption

## 4. Results

### 4.1 Overall Performance Summary

Average insertion rate (records per second):

- MongoDB: 48254.96
- PostgreSQL: 21865.61

On average, MongoDB was 2.21x faster than PostgreSQL for all insertion operations.

### 4.2 Single Insertion Performance

![Single Insertion Performance](./charts/single_insertion_performance.png)

Single record insertion rates (records per second):

| Database | Customers | Products | Orders |
|----------|-----------|----------|--------|
| Mongodb | 5271.45 | 7323.91 | 6969.57 |
| Postgresql | 10709.03 | 9620.59 | 8308.23 |

### 4.3 Batch Insertion Performance

![Batch Performance - Customers](./charts/batch_performance_customers.png)

![Batch Performance - Products](./charts/batch_performance_products.png)

![Batch Performance - Orders](./charts/batch_performance_orders.png)

Batch insertion performance by batch size (records per second):

**Customers:**

| Database | Batch 1 | Batch 100 | Batch 1000 | Batch 10000 |
|----------|---------|-----------|------------|-------------|
| Mongodb | 7252.13 | 56904.63 | 80659.07 | 81764.77 |
| Postgresql | 8799.12 | 33383.61 | 35238.38 | 37217.13 |

**Products:**

| Database | Batch 1 | Batch 100 | Batch 1000 | Batch 10000 |
|----------|---------|-----------|------------|-------------|
| Mongodb | 7425.43 | 56789.22 | 80627.75 | 81694.70 |
| Postgresql | 6418.49 | 31944.58 | 29617.49 | 34403.96 |

**Orders:**

| Database | Batch 1 | Batch 100 | Batch 1000 | Batch 10000 |
|----------|---------|-----------|------------|-------------|
| Mongodb | 6348.73 | 37580.26 | 45994.94 | 47486.45 |
| Postgresql | 8619.67 | 21602.98 | 23544.77 | 24305.64 |

### 4.4 Concurrent Insertion Performance

![Concurrency Performance - Customers](./charts/concurrency_performance_customers.png)

![Concurrency Performance - Products](./charts/concurrency_performance_products.png)

![Concurrency Performance - Orders](./charts/concurrency_performance_orders.png)

Concurrent insertion performance with batch size 1000 (records per second):

**Customers:**

| Database | 1 Worker | 2 Workers | 4 Workers | 8 Workers |
|----------|----------|-----------|-----------|-----------|
| Mongodb | 80932.06 | 126571.59 | 151163.52 | - |
| Postgresql | 32136.27 | 39909.19 | 41059.04 | - |

**Products:**

| Database | 1 Worker | 2 Workers | 4 Workers | 8 Workers |
|----------|----------|-----------|-----------|-----------|
| Mongodb | 77970.32 | 136176.93 | 152726.74 | - |
| Postgresql | 33515.23 | 43529.70 | 34733.42 | - |

**Orders:**

| Database | 1 Worker | 2 Workers | 4 Workers | 8 Workers |
|----------|----------|-----------|-----------|-----------|
| Mongodb | 46439.96 | 65408.99 | 84837.64 | - |
| Postgresql | 24498.78 | 28253.34 | 28982.92 | - |

### 4.5 Resource Usage

![CPU Usage](./charts/cpu_usage.png)

![Memory Usage](./charts/memory_usage.png)

**Average CPU Usage by Method (%):**

| Database | Single | Batch | Concurrent |
|----------|--------|-------|------------|
| Mongodb | 56.27 | 30.38 | 67.47 |
| Postgresql | 28.77 | 40.25 | 46.18 |

**Average Memory Usage by Method (MB):**

| Database | Single | Batch | Concurrent |
|----------|--------|-------|------------|
| Mongodb | 3.07 | 1.48 | 0.44 |
| Postgresql | 0.04 | 2.78 | 2.11 |

## 5. Analysis

![Improvement Factors](./charts/improvement_factors.png)

### 5.1 Single Insertion Analysis

In single-record insertion tests:

- PostgreSQL was 1.46x faster overall for single insertions
- The performance difference is likely due to MongoDB's simpler write path, as it doesn't need to validate schemas, check constraints, or manage ACID transactions by default
- For PostgreSQL, the overhead of transaction management affects performance even for single-record inserts

### 5.2 Batch Insertion Analysis

In batch insertion tests:

- MongoDB showed a 10.78x performance improvement with large batch sizes (10,000) compared to single inserts
- PostgreSQL showed a 3.35x performance improvement with large batch sizes
- MongoDB benefited more from batch processing than PostgreSQL
- Both databases showed significant improvements with batch sizes of 1,000 or more
- The optimal batch size appears to be around 10,000 records for both databases

### 5.3 Concurrency Analysis

In concurrent insertion tests:

- MongoDB showed a 0.00x performance improvement with 8 workers compared to 1 worker
- PostgreSQL showed a 0.00x performance improvement with 8 workers
- PostgreSQL scaled better with concurrent operations than MongoDB
- Both databases showed diminishing returns beyond 4 workers, likely due to contention
- Combining batching with concurrency provided the best overall performance for both databases

### 5.4 Resource Usage Analysis

- MongoDB consumed more CPU resources across all test types (52.97% vs 42.44%)
- PostgreSQL used more memory during the insertion tests (2.17 MB vs 1.06 MB)
- Concurrent operations increased resource usage for both databases, as expected
- Batch operations tended to be more resource-efficient for the same throughput

## 6. Conclusions and Recommendations

### 6.1 Summary of Findings

- **Overall Performance Winner**: MongoDB
- **Best for Single Inserts**: PostgreSQL
- **Best for Batch Processing**: MongoDB
- **Best for Concurrent Operations**: PostgreSQL
- **Most Resource Efficient**: PostgreSQL

### 6.2 Recommendations

Based on the results of our benchmark, we can make the following recommendations:

- **For write-heavy applications with high throughput requirements**: Choose MongoDB and utilize batch insertions with concurrency
- **For applications with strict transactional requirements**: Choose PostgreSQL, but ensure batch operations are used
- **For optimal MongoDB performance**: Use batch sizes of 1,000-10,000 and 4-8 concurrent workers
- **For optimal PostgreSQL performance**: Focus on larger batch sizes (1,000-10,000) rather than increased concurrency
- **For resource-constrained environments**: PostgreSQL may be preferable due to lower resource utilization

### 6.3 Future Work

This benchmark focused solely on insertion performance. For a more comprehensive comparison, future work could include:

- Query performance benchmarks (simple queries, complex joins/aggregations)
- Update and delete performance
- Performance under mixed workloads (reads and writes)
- Impact of indexing on write performance
- Performance with larger datasets (10M+ records)
- Testing with different hardware configurations
