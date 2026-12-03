"""The frontier-LLM step: Qwen3.8-27B on SIE first, Gemini as a fallback. Only used to read, never to decide or compute."""

from __future__ import annotations

import base64
import json
import re
from typing import Any

import requests

from . import sie
from .config import env, model


def _parse_json(text: str) -> dict[str, Any]:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    match = re.search(r"\{.*\}", text, flags=re.S)
    if not match:
        raise ValueError(f"no JSON object in LLM reply: {text[:200]}")
    return json.loads(match.group(0))


def _gemini(prompt: str, image_png: bytes | None) -> str:
    key = env("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not set")
    parts: list[dict[str, Any]] = [{"text": prompt}]
    if image_png:
        parts.append({"inline_data": {"mime_type": "image/png", "data": base64.b64encode(image_png).decode()}})
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model('gemini_fallback')}:generateContent"
    response = requests.post(url, headers={"x-goog-api-key": key}, timeout=120, json={
        "contents": [{"parts": parts}], "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}})
    response.raise_for_status()
    return response.json()["candidates"][0]["content"]["parts"][-1]["text"]


def read_json(purpose: str, prompt: str, image_png: bytes | None = None) -> tuple[dict[str, Any], str]:
    """(parsed JSON, the model that answered)."""
    content: Any = prompt
    if image_png:
        data_url = "data:image/png;base64," + base64.b64encode(image_png).decode()
        content = [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": data_url}}]
    try:
        text = sie.chat(model("llm"), purpose, [{"role": "user", "content": content}], max_tokens=800,
                        response_format={"type": "json_object"})
        return _parse_json(text), model("llm")
    except Exception as sie_error:  # fall back to Gemini, and report both if it fails too
        try:
            return _parse_json(_gemini(prompt, image_png)), model("gemini_fallback")
        except Exception as gemini_error:
            raise RuntimeError(f"SIE LLM failed ({sie_error}); Gemini failed ({gemini_error})") from gemini_error
