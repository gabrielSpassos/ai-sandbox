"""Minimal OpenAI Responses API client using only the Python standard library."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any


class ModelError(RuntimeError):
    pass


def create_response(*, model: str, instructions: str, input_items: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise ModelError("OPENAI_API_KEY is required inside the agent container.")

    body = json.dumps({
        "model": model,
        "instructions": instructions,
        "input": input_items,
        "tools": tools,
    }).encode("utf-8")
    request = urllib.request.Request(
        "https://api.openai.com/v1/responses",
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise ModelError(f"OpenAI API returned HTTP {exc.code}: {detail[:2000]}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise ModelError(f"Could not reach the OpenAI API: {exc}") from exc
