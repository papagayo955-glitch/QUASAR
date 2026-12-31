"""Provider-neutral AI layer. Callers use complete() or run_tools(); only this file knows the vendor SDK.

No key, a refused request or a network failure raises AIUnavailable, and every caller has a non-AI path.
"""

import json
from collections.abc import Callable
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from ..config import get_settings


class AIUnavailable(RuntimeError):
    pass


M = TypeVar("M", bound=BaseModel)


def _client() -> Any:
    s = get_settings()
    if not s.ai_configured:
        raise AIUnavailable("No AI provider is configured.")
    import anthropic
    return anthropic.Anthropic(api_key=s.ai_api_key, timeout=120)


def _call(fn: Callable[[], Any]) -> Any:
    import anthropic
    try:
        return fn()
    except anthropic.AuthenticationError:
        raise AIUnavailable("The AI key was rejected.") from None
    except anthropic.RateLimitError:
        raise AIUnavailable("The AI provider is rate limiting. Try again shortly.") from None
    except anthropic.APIStatusError as e:
        raise AIUnavailable(f"The AI provider returned an error ({e.status_code}).") from None
    except anthropic.APIConnectionError:
        raise AIUnavailable("The AI provider could not be reached.") from None


def _text(r: Any) -> str:
    return "\n".join(b.text for b in r.content if b.type == "text").strip()


def _extra() -> dict[str, Any]:
    s = get_settings()
    return {"model": s.ai_model, "output_config": {"effort": s.ai_effort}}


def complete(system: str, messages: list[dict[str, str]], max_tokens: int = 8000) -> str:
    c = _client()
    r = _call(lambda: c.messages.create(max_tokens=max_tokens, system=system, messages=messages, **_extra()))
    if r.stop_reason not in ("end_turn", "stop_sequence"):
        raise AIUnavailable(f"The AI stopped early ({r.stop_reason}).")
    return _text(r)


def structured[M: BaseModel](system: str, prompt: str, schema: type[M], max_tokens: int = 8000) -> M:
    c = _client()
    try:
        r = _call(lambda: c.messages.parse(max_tokens=max_tokens, system=system, messages=[{"role": "user", "content": prompt}],
                                           output_format=schema, **_extra()))
    except (ValidationError, json.JSONDecodeError):
        raise AIUnavailable("The AI answer did not match the expected structure.") from None
    if r.stop_reason != "end_turn" or r.parsed_output is None:
        raise AIUnavailable(f"The AI gave no usable answer ({r.stop_reason}).")
    return r.parsed_output  # type: ignore[no-any-return]


def run_tools(system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]], execute: Callable[[str, dict[str, Any]], Any],
              max_rounds: int = 8) -> tuple[str, list[dict[str, Any]]]:
    """Manual loop so that every tool call can be logged and shown to the person."""
    c, msgs, used = _client(), list(messages), []
    for _ in range(max_rounds):
        r = _call(lambda: c.messages.create(max_tokens=16000, system=system, tools=tools, messages=msgs, **_extra()))
        if r.stop_reason == "end_turn":
            return _text(r), used
        if r.stop_reason != "tool_use":
            raise AIUnavailable(f"The AI stopped early ({r.stop_reason}).")
        msgs.append({"role": "assistant", "content": r.content})
        results = []
        for b in r.content:
            if b.type != "tool_use":
                continue
            try:
                out, err = execute(b.name, dict(b.input)), False
            except (ValueError, KeyError, TypeError) as e:
                out, err = {"error": str(e)[:300]}, True
            used.append({"tool": b.name, "input": b.input, "ok": not err})
            results.append({"type": "tool_result", "tool_use_id": b.id, "is_error": err,
                            "content": json.dumps(out, ensure_ascii=False, default=str)[:60000]})
        msgs.append({"role": "user", "content": results})
    raise AIUnavailable("The question needed too many steps.")
