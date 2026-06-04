"""Unified LLM wrapper supporting Anthropic and OpenAI.

Routing:
- MODEL starting with "claude" -> Anthropic
- MODEL starting with "gpt"    -> OpenAI
If the primary provider errors (e.g. quota), it falls back to the other provider
when that key is configured, so a single call site works with either vendor.
"""
import json
import logging
from app.config import (
    ANTHROPIC_API_KEY,
    OPENAI_API_KEY,
    MODEL,
    FALLBACK_MODEL,
)

logger = logging.getLogger(__name__)

_anthropic = None
_openai = None


def _anthropic_client():
    global _anthropic
    if _anthropic is None:
        from anthropic import Anthropic
        _anthropic = Anthropic(api_key=ANTHROPIC_API_KEY)
    return _anthropic


def _openai_client():
    global _openai
    if _openai is None:
        from openai import OpenAI
        _openai = OpenAI(api_key=OPENAI_API_KEY)
    return _openai


def _call_anthropic(prompt, system, max_tokens, temperature, tool_schema, model):
    kwargs = dict(
        model=model,
        max_tokens=max_tokens,
        temperature=temperature,
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    if tool_schema:
        kwargs["tools"] = [{
            "name": "output",
            "description": "Structured output",
            "input_schema": tool_schema,
        }]
        kwargs["tool_choice"] = {"type": "tool", "name": "output"}

    resp = _anthropic_client().messages.create(**kwargs)
    if tool_schema:
        for block in resp.content:
            if getattr(block, "type", None) == "tool_use":
                return json.dumps(block.input)
        return "{}"
    return resp.content[0].text


def _call_openai(prompt, system, max_tokens, temperature, tool_schema, model):
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]
    if tool_schema:
        resp = _openai_client().chat.completions.create(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            messages=messages,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "output",
                    "schema": tool_schema,
                    "strict": False,
                },
            },
        )
        return resp.choices[0].message.content
    resp = _openai_client().chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        temperature=temperature,
        messages=messages,
    )
    return resp.choices[0].message.content


def _route(model):
    if model.startswith("claude"):
        return "anthropic"
    return "openai"


def call_llm(prompt, system="You are a data analysis assistant.",
             max_tokens=1500, temperature=0.3, tool_schema=None):
    """Call the configured LLM, falling back on provider error."""
    providers = [(_route(MODEL), MODEL)]
    fb_provider = _route(FALLBACK_MODEL)
    if FALLBACK_MODEL != MODEL:
        providers.append((fb_provider, FALLBACK_MODEL))

    last_err = None
    for provider, model in providers:
        # skip providers without a key
        if provider == "anthropic" and not ANTHROPIC_API_KEY:
            continue
        if provider == "openai" and not OPENAI_API_KEY:
            continue
        try:
            if provider == "anthropic":
                return _call_anthropic(prompt, system, max_tokens, temperature, tool_schema, model)
            return _call_openai(prompt, system, max_tokens, temperature, tool_schema, model)
        except Exception as e:  # noqa: BLE001
            last_err = e
            logger.warning(f"{provider}:{model} failed: {e}. Trying fallback.")
            continue

    raise RuntimeError(f"All LLM providers failed. Last error: {last_err}")
