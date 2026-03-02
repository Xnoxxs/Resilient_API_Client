# Resilient API Client (Threaded & Async)

This project implements a resilient, rate-limited API client for a faulty FastAPI server.

The server:
- Exposes `/item/{item_id}`
- Is rate-limited (~20 requests/sec per client IP)
- Occasionally returns random `500` errors
- Returns deterministic `Order` objects
- Provides Swagger UI at `/docs`

The client is designed to handle these constraints safely and efficiently.

---

## Implementations

The project contains two implementations:

- `client_threads.py` – Threaded (synchronous)
- `client_async.py` – Async (asyncio-based)

Either script satisfies the assignment requirements.

---

## Features

### ✅ Concurrency
- ThreadPoolExecutor (threaded version)
- asyncio tasks + Semaphore (async version)

### ✅ Rate Limiting
- Client-side limit set to 18 requests/sec
- Async version uses `aiolimiter.AsyncLimiter`
- Prevents server overload

### ✅ Retry Logic
- `429 Too Many Requests` → Reads `Retry-After` header and waits
- `5xx` errors → Retries after 1 second
- Timeouts / transport errors → Retries
- Bounded retry attempts (max 5)
- Non-retryable 4xx errors are logged and skipped

### ✅ Logging
- Retries logged at WARNING level
- Final failures logged at ERROR level
- Clean structured output

### ✅ CSV Output
- Fetches IDs `1..1000`
- Extracts only flat fields:
  - `order_id`
  - `account_id`
  - `company`
  - `status`
  - `currency`
  - `subtotal`
  - `tax`
  - `total`
  - `created_at`
- Nested fields (`contact`, `lines`) are ignored
- Output files:
  - `items_threads.csv`
  - `items_async.csv`
- Compatible with Pandas and Excel

---

## Installation

Create and activate a virtual environment:

```bash
python3.13 -m venv .venv
source .venv/bin/activate