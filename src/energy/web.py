"""HTTP requests with retries, shared by all sources."""

import logging
import time

import requests

log = logging.getLogger(__name__)

HEADERS = {"User-Agent": "ireland-energy-forecast (portfolio project)"}
WAITS = [5, 20, 60]  # seconds before each new try


def get_json(url: str, params: dict) -> dict:
    for wait in [*WAITS, None]:
        try:
            answer = requests.get(url, params=params, headers=HEADERS, timeout=60)
            if answer.status_code != 429 and answer.status_code < 500:
                if answer.status_code >= 400:
                    raise RuntimeError(f"{url} refused the request: {answer.status_code} {answer.text[:200]}")
                return answer.json()
            problem = f"HTTP {answer.status_code}"
        except (requests.ConnectionError, requests.Timeout, requests.JSONDecodeError) as error:
            problem = type(error).__name__
        if wait is None:
            raise RuntimeError(f"{url} failed after {len(WAITS) + 1} tries: {problem}")
        log.warning("%s, trying again in %s s", problem, wait)
        time.sleep(wait)
