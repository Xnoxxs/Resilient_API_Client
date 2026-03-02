import asyncio
import csv
import logging
from typing import Optional

import httpx
from aiolimiter import AsyncLimiter


BASE_URL = "http://127.0.0.1:8000/item/{}"
OUTPUT_FILE = "items_async.csv"

RATE_LIMIT = 18          # requests per second
MAX_CONCURRENCY = 50     # cap in-flight requests
MAX_RETRIES = 5


# -----------------------------
# Logging
# -----------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

logger = logging.getLogger(__name__)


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
# Fetch with retry
# -----------------------------

async def fetch_order(
    client: httpx.AsyncClient,
    item_id: int,
    limiter: AsyncLimiter,
    semaphore: asyncio.Semaphore,
) -> Optional[dict]:

    url = BASE_URL.format(item_id)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            async with limiter:
                async with semaphore:
                    response = await client.get(url, timeout=2.0)

            if response.status_code == 200:
                return response.json()

            elif response.status_code == 429:
                retry_after = int(response.headers.get("Retry-After", "1"))
                logger.warning(
                    f"[{item_id}] 429 Too Many Requests. "
                    f"Sleeping {retry_after}s (attempt {attempt})"
                )
                await asyncio.sleep(retry_after)

            elif 500 <= response.status_code < 600:
                logger.warning(
                    f"[{item_id}] Server error {response.status_code}. "
                    f"Retrying in 1s (attempt {attempt})"
                )
                await asyncio.sleep(1)

            else:
                logger.error(
                    f"[{item_id}] Non-retryable error {response.status_code}"
                )
                return None

        except httpx.RequestError as e:
            logger.warning(
                f"[{item_id}] Transport error: {e}. "
                f"Retrying in 1s (attempt {attempt})"
            )
            await asyncio.sleep(1)

    logger.error(f"[{item_id}] Failed after {MAX_RETRIES} attempts")
    return None


# -----------------------------
# Main async runner
# -----------------------------

async def main():
    limiter = AsyncLimiter(RATE_LIMIT, 1)
    semaphore = asyncio.Semaphore(MAX_CONCURRENCY)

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

    async with httpx.AsyncClient() as client:
        tasks = [
            fetch_order(client, item_id, limiter, semaphore)
            for item_id in range(1, 1001)
        ]

        results = await asyncio.gather(*tasks)

    # Write CSV synchronously (allowed by assignment)
    with open(OUTPUT_FILE, "w", newline="") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()

        for result in results:
            if result:
                writer.writerow(extract_fields(result))

    logger.info("Finished downloading orders (async).")


if __name__ == "__main__":
    asyncio.run(main())