
import time
import csv
import logging
from typing import Optional
from concurrent.futures import ThreadPoolExecutor, as_completed

import httpx


BASE_URL = "http://127.0.0.1:8000/item/{}"
OUTPUT_FILE = "items_threads.csv"

MAX_WORKERS = 10
MAX_RETRIES = 5
RATE_LIMIT_PER_SECOND = 18


# -----------------------------
# Logging
# -----------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

logger = logging.getLogger(__name__)


# -----------------------------
# Simple global rate limiter
# -----------------------------

class RateLimiter:
    def __init__(self, rate_per_second: int):
        self.interval = 1.0 / rate_per_second
        self.last_call = 0.0

    def wait(self):
        now = time.time()
        elapsed = now - self.last_call
        if elapsed < self.interval:
            time.sleep(self.interval - elapsed)
        self.last_call = time.time()


rate_limiter = RateLimiter(RATE_LIMIT_PER_SECOND)


# -----------------------------
# Fetch logic with retry
# -----------------------------

def fetch_order(client: httpx.Client, item_id: int) -> Optional[dict]:
    url = BASE_URL.format(item_id)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            rate_limiter.wait()

            response = client.get(url, timeout=2.0)

            if response.status_code == 200:
                return response.json()

            elif response.status_code == 429:
                retry_after = int(response.headers.get("Retry-After", "1"))
                logger.warning(
                    f"[{item_id}] 429 Too Many Requests. "
                    f"Sleeping {retry_after}s (attempt {attempt})"
                )
                time.sleep(retry_after)

            elif 500 <= response.status_code < 600:
                logger.warning(
                    f"[{item_id}] Server error {response.status_code}. "
                    f"Retrying in 1s (attempt {attempt})"
                )
                time.sleep(1)

            else:
                logger.error(
                    f"[{item_id}] Non-retryable error {response.status_code}"
                )
                return None

        except httpx.RequestError as e:
            logger.warning(
                f"[{item_id}] Transport error: {e}. Retrying in 1s (attempt {attempt})"
            )
            time.sleep(1)

    logger.error(f"[{item_id}] Failed after {MAX_RETRIES} attempts")
    return None


# -----------------------------
# Extract flat fields
# -----------------------------

def extract_fields(order_json: dict) -> dict:
    return {
        "order_id": order_json["order_id"],
        "account_id": order_json["account_id"],
        "company": order_json["company"],
        "status": order_json["status"],
        "currency": order_json["currency"],
        "subtotal": order_json["subtotal"],
        "tax": order_json["tax"],
        "total": order_json["total"],
        "created_at": order_json["created_at"],
    }


# -----------------------------
# Main
# -----------------------------

def main():
    fieldnames = [
        "order_id",
        "account_id",
        "company",
        "status",
        "currency",
        "subtotal",
        "tax",
        "total",
        "created_at",
    ]

    with httpx.Client() as client:
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {
                executor.submit(fetch_order, client, item_id): item_id
                for item_id in range(1, 1001)
            }

            with open(OUTPUT_FILE, "w", newline="") as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()

                for future in as_completed(futures):
                    result = future.result()
                    if result:
                        writer.writerow(extract_fields(result))

    logger.info("Finished downloading orders.")


if __name__ == "__main__":
    main()