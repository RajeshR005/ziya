import logging
import os
import threading
import time
from collections import deque
from typing import Optional

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from langchain.agents import create_agent
from langchain.agents.middleware import ModelRequest, dynamic_prompt
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.deps import get_db, get_verified_user_from_token
from ziya.prompts import system_prompt
from ziya.tools import (
    filter_products,
    get_all_brands,
    get_all_categories,
    get_product_reviews,
    manage_cart_items,
    one_product_details,
    show_cart,
)
from ziya.tools.auth_tool import get_request_token, reset_request_token, set_request_token

load_dotenv()

logger = logging.getLogger("ziya.chat")

router = APIRouter(tags=["Chat"])
optional_bearer = HTTPBearer(auto_error=False)

# Shared checkpointer for chat sessions with thread ownership & bounded memory
memory = InMemorySaver()
_thread_owners: dict[str, Optional[int]] = {}
_thread_last_seen: dict[str, float] = {}
_thread_lock = threading.Lock()
_rate_limit_buckets: dict[str, deque[float]] = {}
_rate_limit_lock = threading.Lock()
_agent_lock = threading.Lock()
_agent_instance = None

MAX_CHAT_MESSAGE_LENGTH = 4000
MAX_THREAD_ID_LENGTH = 128
AGENT_RECURSION_LIMIT = 12
MAX_TRACKED_THREADS = 1000
MAX_MESSAGES_PER_THREAD = 40


def _get_rate_limit_per_min() -> int:
    raw = os.getenv("CHAT_RATE_LIMIT_PER_MIN", "30")
    try:
        val = int(raw)
        return val if val > 0 else 30
    except ValueError:
        return 30


@dynamic_prompt
def _auth_aware_system_prompt(request: ModelRequest) -> str:
    """Inject server-verified authentication status into the system prompt per turn."""
    if get_request_token():
        auth_state = (
            "AUTHENTICATED (the user is signed in for this request; "
            "call manage_cart_items or show_cart directly for cart requests)"
        )
    else:
        auth_state = (
            "NOT AUTHENTICATED (browsing/search/details/reviews allowed; "
            "cart operations will return authentication_required)"
        )
    return f"{system_prompt}\n\n## Live Request Session State\n- Current user authentication status: {auth_state}"


def get_agent():
    """Lazily initialize and cache the LangGraph shopping agent."""
    global _agent_instance
    if _agent_instance is None:
        with _agent_lock:
            if _agent_instance is None:
                llm = ChatGroq(
                    model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
                    timeout=30.0,
                    max_retries=2,
                )
                _agent_instance = create_agent(
                    llm,
                    tools=[
                        get_all_categories,
                        get_all_brands,
                        filter_products,
                        one_product_details,
                        get_product_reviews,
                        manage_cart_items,
                        show_cart,
                    ],
                    checkpointer=memory,
                    middleware=[_auth_aware_system_prompt],
                )
    return _agent_instance


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=MAX_CHAT_MESSAGE_LENGTH)
    thread_id: str = Field(..., min_length=1, max_length=MAX_THREAD_ID_LENGTH)
    access_token: Optional[str] = None

    @field_validator("message", "thread_id")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty")
        return cleaned


class ChatResponse(BaseModel):
    reply: str
    thread_id: str


def _authorize_thread(thread_id: str, user_id: Optional[int]) -> None:
    """Ensure conversation threads cannot be accessed across different users."""
    now = time.monotonic()
    with _thread_lock:
        if thread_id in _thread_owners:
            owner_id = _thread_owners[thread_id]
            if owner_id is not None and owner_id != user_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied for this conversation thread.",
                )
            if owner_id is None and user_id is not None:
                _thread_owners[thread_id] = user_id
        else:
            if len(_thread_owners) >= MAX_TRACKED_THREADS:
                oldest_tid = min(_thread_last_seen, key=_thread_last_seen.get)
                _thread_owners.pop(oldest_tid, None)
                _thread_last_seen.pop(oldest_tid, None)
            _thread_owners[thread_id] = user_id
        _thread_last_seen[thread_id] = now


def _enforce_rate_limit(bucket_key: str) -> None:
    """Apply a sliding 60-second rate limit per user or thread."""
    limit = _get_rate_limit_per_min()
    now = time.monotonic()
    cutoff = now - 60.0
    with _rate_limit_lock:
        bucket = _rate_limit_buckets.setdefault(bucket_key, deque())
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many chat requests. Please wait a moment before sending another message.",
            )
        bucket.append(now)


def _trim_thread_history_if_needed(agent_instance, config: dict) -> None:
    """Keep checkpointer memory bounded for long conversations."""
    try:
        state = agent_instance.get_state(config)
        values = getattr(state, "values", None) or {}
        messages = values.get("messages") or []
        if len(messages) > MAX_MESSAGES_PER_THREAD:
            trimmed = messages[-MAX_MESSAGES_PER_THREAD:]
            agent_instance.update_state(config, {"messages": trimmed})
    except Exception:
        # Non-fatal if mocked agent or checkpointer does not implement get_state
        pass


@router.post("/chat", response_model=ChatResponse, description="Chat with the Ziya AI Shopping Assistant")
def chat(
    request: ChatRequest,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(optional_bearer),
    db: Session = Depends(get_db),
):
    raw_token = credentials.credentials if credentials else request.access_token
    verified_user_id: Optional[int] = None

    if raw_token:
        user = get_verified_user_from_token(raw_token, db)
        verified_user_id = user.id

    _authorize_thread(request.thread_id, verified_user_id)
    rate_key = f"user:{verified_user_id}" if verified_user_id is not None else f"thread:{request.thread_id}"
    _enforce_rate_limit(rate_key)

    config = {
        "configurable": {"thread_id": request.thread_id},
        "recursion_limit": AGENT_RECURSION_LIMIT,
    }

    token_reset = set_request_token(raw_token if verified_user_id is not None else None)
    started = time.perf_counter()
    try:
        agent_instance = get_agent()
        _trim_thread_history_if_needed(agent_instance, config)
        result = agent_instance.invoke(
            {"messages": [{"role": "user", "content": request.message}]},
            config=config,
        )
        messages = result.get("messages") or []
        reply = messages[-1].content if messages else ""
        if not isinstance(reply, str):
            reply = str(reply)
        return ChatResponse(reply=reply, thread_id=request.thread_id)
    except HTTPException:
        raise
    except Exception:
        elapsed = time.perf_counter() - started
        logger.exception("Chat invocation failed (thread=%s, elapsed=%.2fs)", request.thread_id, elapsed)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="I'm having trouble processing your request right now. Please try again shortly.",
        )
    finally:
        reset_request_token(token_reset)
