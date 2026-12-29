#!/usr/bin/env python3
"""Minimal OpenAI-compatible chat smoke test for AI API Bridge.

Uses only the Python standard library. The API key is never printed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Iterable

DEFAULT_BASE_URL = "https://api.ai-apibridge.org/v1"
DEFAULT_MODEL = "deepseek-v4.1-flash"
USER_AGENT = "ai-apibridge-devkit/1.0"


class SmokeError(RuntimeError):
    pass


def build_request(
    *,
    base_url: str,
    model: str,
    prompt: str,
    max_tokens: int,
    stream: bool,
) -> tuple[str, dict[str, Any]]:
    endpoint = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Answer briefly and directly."},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": max_tokens,
        "stream": stream,
    }
    return endpoint, payload


def send_request(
    *,
    endpoint: str,
    payload: dict[str, Any],
    api_key: str,
    timeout: int,
) -> tuple[str | None, Any]:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        endpoint,
        data=body,
        method="POST",
        headers={
            "Accept": "text/event-stream" if payload["stream"] else "application/json",
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            request_id = response.headers.get("x-oneapi-request-id") or response.headers.get(
                "x-request-id"
            )
            if payload["stream"]:
                # Read the response while the context manager is still open. Returning
                # the file object here would hand a closed stream to consume_stream().
                return request_id, list(response)
            return request_id, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")[:1200]
        raise SmokeError(f"HTTP {exc.code}: {error_body}") from None
    except urllib.error.URLError as exc:
        raise SmokeError(f"network error: {exc.reason}") from None
    except json.JSONDecodeError as exc:
        raise SmokeError(f"response was not valid JSON: {exc}") from None


def summarize_chat(body: dict[str, Any]) -> dict[str, Any]:
    choices = body.get("choices") or []
    if not choices:
        raise SmokeError(f"response has no choices: {body}")
    choice = choices[0]
    message = choice.get("message") or {}
    content = message.get("content")
    tool_calls = message.get("tool_calls")
    if content is None and not tool_calls:
        raise SmokeError(f"response has no message content or tool calls: {body}")
    return {
        "content": content if isinstance(content, str) else json.dumps(content, ensure_ascii=False),
        "finish_reason": choice.get("finish_reason"),
        "id": body.get("id"),
        "model": body.get("model"),
        "usage": body.get("usage") or {},
    }


def consume_stream(response: Iterable[bytes]) -> dict[str, Any]:
    chunks = []
    finish_reason = None
    saw_done = False
    response_id = None
    for raw_line in response:
        line = raw_line.decode("utf-8", errors="replace").strip()
        if not line or line.startswith(":"):
            continue
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            saw_done = True
            break
        try:
            event = json.loads(data)
        except json.JSONDecodeError as exc:
            raise SmokeError(f"invalid SSE JSON {data[:200]!r}: {exc}") from None
        response_id = response_id or event.get("id")
        choices = event.get("choices") or []
        if choices:
            choice = choices[0]
            delta = choice.get("delta") or {}
            piece = delta.get("content")
            if isinstance(piece, str):
                chunks.append(piece)
            finish_reason = choice.get("finish_reason") or finish_reason
    if not chunks:
        raise SmokeError("stream completed without text content")
    return {
        "content": "".join(chunks),
        "finish_reason": finish_reason,
        "id": response_id,
        "saw_done": saw_done,
        "chunk_count": len(chunks),
    }


def run_mode(
    *,
    endpoint: str,
    base_url: str,
    api_key: str,
    model: str,
    prompt: str,
    max_tokens: int,
    stream: bool,
    timeout: int,
) -> bool:
    _, payload = build_request(
        base_url=base_url,
        model=model,
        prompt=prompt,
        max_tokens=max_tokens,
        stream=stream,
    )
    label = "streaming" if stream else "non-streaming"
    started = time.perf_counter()
    try:
        request_id, result = send_request(
            endpoint=endpoint,
            payload=payload,
            api_key=api_key,
            timeout=timeout,
        )
        if stream:
            summary = consume_stream(result)
        else:
            summary = summarize_chat(result)
        elapsed = time.perf_counter() - started
        print(f"[PASS] {label} · {elapsed:.2f}s · model={summary.get('model') or model}")
        if request_id:
            print(f"       request id: {request_id}")
        print(f"       reply: {summary['content'][:300]!r}")
        if summary.get("finish_reason"):
            print(f"       finish_reason: {summary['finish_reason']}")
        if stream:
            print(f"       chunks: {summary['chunk_count']} · [DONE]: {summary['saw_done']}")
        elif summary.get("usage"):
            print(f"       usage: {json.dumps(summary['usage'], ensure_ascii=False)}")
        return True
    except SmokeError as exc:
        elapsed = time.perf_counter() - started
        print(f"[FAIL] {label} · {elapsed:.2f}s · {exc}", file=sys.stderr)
        return False
    except TimeoutError:
        elapsed = time.perf_counter() - started
        print(f"[FAIL] {label} · {elapsed:.2f}s · request timed out", file=sys.stderr)
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url",
        default=os.environ.get("AI_API_BRIDGE_BASE_URL", DEFAULT_BASE_URL),
        help="OpenAI-compatible base URL, including /v1",
    )
    parser.add_argument(
        "--api-key",
        default=os.environ.get("AI_API_BRIDGE_API_KEY", ""),
        help="API key (or set AI_API_BRIDGE_API_KEY)",
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("AI_API_BRIDGE_MODEL", DEFAULT_MODEL),
    )
    parser.add_argument("--prompt", default="Reply with the word: ok")
    parser.add_argument("--max-tokens", type=int, default=16)
    parser.add_argument(
        "--mode",
        choices=("chat", "stream", "both"),
        default="both",
        help="Chat completion shape(s) to test",
    )
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the request that would be sent and exit",
    )
    args = parser.parse_args()

    endpoint, payload = build_request(
        base_url=args.base_url,
        model=args.model,
        prompt=args.prompt,
        max_tokens=args.max_tokens,
        stream=args.mode != "chat",
    )
    if args.dry_run:
        redacted = dict(payload)
        print(json.dumps({"endpoint": endpoint, "payload": redacted}, ensure_ascii=False, indent=2))
        return 0

    if not args.api_key:
        print(
            "missing API key: pass --api-key or set AI_API_BRIDGE_API_KEY",
            file=sys.stderr,
        )
        return 2

    modes = [False, True] if args.mode == "both" else [args.mode == "stream"]
    passed = 0
    for stream in modes:
        if run_mode(
            endpoint=endpoint,
            base_url=args.base_url,
            api_key=args.api_key,
            model=args.model,
            prompt=args.prompt,
            max_tokens=args.max_tokens,
            stream=stream,
            timeout=args.timeout,
        ):
            passed += 1
    print(f"{passed}/{len(modes)} request shape(s) passed")
    return 0 if passed == len(modes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
