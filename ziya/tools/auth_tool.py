import os
from contextvars import ContextVar, Token
from typing import Optional

import requests
from dotenv import load_dotenv
from langchain.tools import tool

load_dotenv()

BASE_API_URL = (os.getenv("BASE_API_URL") or "http://127.0.0.1:8000/ziya").rstrip("/")
HTTP_TIMEOUT_SECONDS = 10

_request_access_token: ContextVar[Optional[str]] = ContextVar(
    "ziya_request_access_token", default=None
)


def set_request_token(token: Optional[str]) -> Token:
    """Bind a per-request JWT token to the current execution context."""
    return _request_access_token.set(token)


def reset_request_token(reset_token: Token) -> None:
    """Restore the previous execution context token."""
    _request_access_token.reset(reset_token)


def get_request_token() -> Optional[str]:
    """Return the JWT token bound to the current execution context."""
    return _request_access_token.get()


def auth_headers() -> dict[str, str]:
    """Build Authorization headers for the current context, if authenticated."""
    token = get_request_token()
    if not token:
        return {}
    return {"Authorization": f"Bearer {token}"}


@tool
def login(username: str, password: str) -> dict:
    """
    Authenticate a registered user in the CLI session and bind their JWT token
    to the current session context.

    Use this tool only in CLI mode when authentication is required for cart
    operations (adding, updating, removing, or viewing cart items).
    Do not use this tool for product discovery or viewing product details.

    Required inputs:
    - username: Registered email address
    - password: User password
    """
    try:
        response = requests.post(
            f"{BASE_API_URL}/login",
            data={"username": username, "password": password},
            timeout=HTTP_TIMEOUT_SECONDS,
        )
    except requests.RequestException:
        return {
            "authenticated": False,
            "error": "Unable to reach the authentication service. Please try again.",
        }

    try:
        data = response.json()
    except ValueError:
        return {
            "authenticated": False,
            "error": "Authentication service returned an invalid response.",
        }

    if response.status_code != 200 or "access_token" not in data:
        detail = data.get("detail") or data.get("msg") or "Invalid credentials."
        return {"authenticated": False, "error": detail}

    _request_access_token.set(data["access_token"])
    return {
        "authenticated": True,
        "msg": "Login successful. You are now authenticated for cart operations.",
    }
