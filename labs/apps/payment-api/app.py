import asyncio
import os
import random
from time import perf_counter

from fastapi import FastAPI, Response
from fastapi.responses import JSONResponse
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Histogram,
    generate_latest,
)

app = FastAPI(title="Sentinel Payment API")

ERROR_RATE = float(os.getenv("ERROR_RATE", "0"))
LATENCY_MS = int(os.getenv("LATENCY_MS", "50"))

if not 0 <= ERROR_RATE <= 1:
    raise ValueError("ERROR_RATE must be between 0 and 1")

if LATENCY_MS < 0:
    raise ValueError("LATENCY_MS cannot be negative")


REQUESTS = Counter(
    "payment_http_requests_total",
    "Total payment requests",
    ["method", "route", "status"],
)

DURATION = Histogram(
    "payment_http_request_duration_seconds",
    "Payment request duration",
    ["route"],
    buckets=(
        0.01,
        0.025,
        0.05,
        0.1,
        0.25,
        0.5,
        1,
        2,
        5,
        10,
    ),
)


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.get("/metrics")
async def metrics():
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )


@app.get("/payment")
async def payment():
    started = perf_counter()
    status = 200

    try:
        await asyncio.sleep(LATENCY_MS / 1000)

        if random.random() < ERROR_RATE:
            status = 500

            return JSONResponse(
                status_code=500,
                content={"error": "Payment processing failed"},
            )

        return {"status": "payment successful"}

    finally:
        REQUESTS.labels(
            method="GET",
            route="/payment",
            status=str(status),
        ).inc()

        DURATION.labels(route="/payment").observe(perf_counter() - started)
