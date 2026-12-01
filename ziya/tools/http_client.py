import os
import time
from typing import Any, Optional

import requests
from dotenv import load_dotenv

from ziya.tools.auth_tool import auth_headers

load_dotenv()

DEFAULT_TIMEOUT_SECONDS = 10.0
MAX_GET_ATTEMPTS = 2
RETRYABLE_STATUS_CODES = {502, 503, 504}


def get_base_api_url() -> str:
    """Resolve the backend API base URL dynamically from environment."""
    return (os.getenv("BASE_API_URL") or "http://127.0.0.1:8000/ziya").rstrip("/")


def _parse_response(response: requests.Response) -> Any:
    """Parse HTTP response into structured data or a safe error dictionary."""
    try:
        payload = response.json()
    except ValueError:
        payload = None

    if response.status_code == 401:
        return {
            "error": True,
            "error_type": "authentication_required",
            "status_code": 401,
            "msg": "Please sign in using the Sign In button to continue.",
        }

    if response.status_code >= 400:
        detail = None
        if isinstance(payload, dict):
            detail = payload.get("detail") or payload.get("msg")
        return {
            "error": True,
            "error_type": "api_error",
            "status_code": response.status_code,
            "msg": detail or f"Request failed with status {response.status_code}.",
        }

    if payload is None:
        return {
            "error": True,
            "error_type": "invalid_response",
            "status_code": response.status_code,
            "msg": "Shopping service returned an unexpected response format.",
        }

    return payload


def api_get(
    path: str,
    *,
    params: Optional[dict[str, Any]] = None,
    authenticated: bool = False,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> Any:
    """Execute an idempotent GET request with bounded retry on transient failures."""
    headers = auth_headers() if authenticated else {}
    if authenticated and not headers:
        return {
            "error": True,
            "error_type": "authentication_required",
            "status_code": 401,
            "msg": "Please sign in using the Sign In button to continue.",
        }

    url = f"{get_base_api_url()}{path}"
    clean_params = {k: v for k, v in (params or {}).items() if v is not None}

    last_error = None
    for attempt in range(MAX_GET_ATTEMPTS):
        try:
            response = requests.get(
                url,
                params=clean_params,
                headers=headers,
                timeout=timeout,
            )
            if response.status_code in RETRYABLE_STATUS_CODES and attempt < MAX_GET_ATTEMPTS - 1:
                time.sleep(0.2)
                continue
            return _parse_response(response)
        except requests.Timeout:
            last_error = "timeout"
        except requests.RequestException:
            last_error = "connection_error"

        if attempt < MAX_GET_ATTEMPTS - 1:
            time.sleep(0.2)

    msg = (
        "The shopping service timed out. Please try again shortly."
        if last_error == "timeout"
        else "Unable to reach the shopping service right now. Please try again shortly."
    )
    return {"error": True, "error_type": last_error or "network_error", "msg": msg}


def api_post(
    path: str,
    *,
    params: Optional[dict[str, Any]] = None,
    json_body: Any = None,
    authenticated: bool = False,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> Any:
    """Execute a POST request without retrying non-idempotent mutations."""
    headers = auth_headers() if authenticated else {}
    if authenticated and not headers:
        return {
            "error": True,
            "error_type": "authentication_required",
            "status_code": 401,
            "msg": "Please sign in using the Sign In button to continue.",
        }

    url = f"{get_base_api_url()}{path}"
    clean_params = {k: v for k, v in (params or {}).items() if v is not None}

    try:
        response = requests.post(
            url,
            params=clean_params,
            json=json_body,
            headers=headers,
            timeout=timeout,
        )
        return _parse_response(response)
    except requests.Timeout:
        return {
            "error": True,
            "error_type": "timeout",
            "msg": "The shopping service timed out. Please check your cart before retrying.",
        }
    except requests.RequestException:
        return {
            "error": True,
            "error_type": "connection_error",
            "msg": "Unable to reach the shopping service right now. Please try again shortly.",
        }
