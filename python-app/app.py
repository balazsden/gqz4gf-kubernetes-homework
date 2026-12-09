"""One image, two roles: HTTP API or configurable concurrent load generator."""
import json
import logging
import math
import os
import signal
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests
from flask import Flask, jsonify, request

VERSION = "2.0"
MESSAGE = "Hello from Python 2.0! Rolling update successful."
app = Flask(__name__)
stop = threading.Event()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


@app.get("/health")
def health():
    return jsonify(status="ok"), 200


@app.get("/api/message")
def message():
    return jsonify(message=MESSAGE, application="Kubernetes homework")


@app.get("/api/info")
def info():
    return jsonify(hostname=socket.gethostname(), version=VERSION)


@app.get("/api/compute")
def compute():
    try:
        seconds = float(request.args.get("seconds", "1"))
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError()
    except ValueError:
        return jsonify(error="seconds must be a finite non-negative number"), 400
    seconds = min(seconds, 15.0)
    started = time.monotonic()
    deadline = started + seconds
    candidate, primes = 2, 0
    # Check the wall-clock deadline on every candidate, even under CPU throttling.
    while time.monotonic() < deadline:
        prime = True
        for divisor in range(2, math.isqrt(candidate) + 1):
            if candidate % divisor == 0:
                prime = False
                break
        primes += int(prime)
        candidate += 1
    return jsonify(hostname=socket.gethostname(), execution_time=round(time.monotonic() - started, 3),
                   calculation="prime numbers", result=primes, requested_seconds=seconds)


def load_generator():
    def number(name, default, minimum, maximum, integer=False):
        raw = os.getenv(name, str(default))
        value = int(raw) if integer else float(raw)
        if not math.isfinite(value) or not minimum <= value <= maximum:
            raise ValueError(f"Invalid {name}: {raw}")
        return value

    url = os.environ["BACKEND_URL"].rstrip("/")
    interval = number("REQUEST_INTERVAL", 1, 0, 3600)
    duration = number("COMPUTE_DURATION", 5, 0, 15)
    concurrency = number("CONCURRENT_REQUESTS", 3, 1, 64, integer=True)
    logging.info("configuration %s", json.dumps(dict(BACKEND_URL=url, REQUEST_INTERVAL=interval,
                 COMPUTE_DURATION=duration, CONCURRENT_REQUESTS=concurrency)))
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda *_: stop.set())

    def send(_):
        try:
            response = requests.get(f"{url}/api/compute", params={"seconds": duration}, timeout=(5, 60))
            response.raise_for_status()
            logging.info("request status=%s response=%s", response.status_code, response.text.strip())
        except requests.RequestException as exc:
            logging.error("request failed: %s", exc)

    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        while not stop.is_set():
            list(executor.map(send, range(concurrency)))
            stop.wait(interval)


if __name__ == "__main__":
    mode = os.getenv("APP_MODE", "server")
    if mode == "load-generator":
        load_generator()
    elif mode == "server":
        os.execvp("gunicorn", ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--threads", "2",
                              "--timeout", "90", "--access-logfile", "-", "app:app"])
    else:
        raise SystemExit(f"Unknown APP_MODE: {mode}")
