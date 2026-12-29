"""Unit tests for the chat smoke test; no network calls."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.smoke_test import (  # noqa: E402
    SmokeError,
    build_request,
    run_mode,
    summarize_chat,
)


class FakeResponse:
    def __init__(self, lines: list[str]) -> None:
        self._lines = [line.encode("utf-8") for line in lines]

    def __iter__(self):
        return iter(self._lines)


class LocalChatHandler(BaseHTTPRequestHandler):
    """Tiny local OpenAI-compatible endpoint for an end-to-end streaming test."""

    def log_message(self, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length))
        if body.get("stream"):
            payload = (
                'data: {"id":"r1","choices":[{"delta":{"content":"o"}}]}\n\n'
                'data: {"id":"r1","choices":[{"delta":{"content":"k"},'
                '"finish_reason":"stop"}]}\n\n'
                "data: [DONE]\n\n"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        payload = json.dumps(
            {
                "id": "r0",
                "model": "demo",
                "choices": [
                    {
                        "message": {"content": "ok"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"total_tokens": 3},
            }
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


class SmokeTestUnits(unittest.TestCase):
    def test_request_path_and_payload(self) -> None:
        endpoint, payload = build_request(
            base_url="https://example.test/v1/",
            model="demo",
            prompt="hello",
            max_tokens=5,
            stream=False,
        )
        self.assertEqual(endpoint, "https://example.test/v1/chat/completions")
        self.assertEqual(payload["model"], "demo")
        self.assertFalse(payload["stream"])

    def test_summarize_chat(self) -> None:
        summary = summarize_chat(
            {
                "id": "req_1",
                "model": "demo",
                "choices": [
                    {"message": {"content": "ok"}, "finish_reason": "stop"}
                ],
                "usage": {"total_tokens": 3},
            }
        )
        self.assertEqual(summary["content"], "ok")
        self.assertEqual(summary["usage"]["total_tokens"], 3)

    def test_empty_choices_fail(self) -> None:
        with self.assertRaises(SmokeError):
            summarize_chat({"choices": []})

    def test_stream_parsing(self) -> None:
        from tools.smoke_test import consume_stream

        lines = [
            'data: {"id":"r1","choices":[{"delta":{"content":"o"}}]}\n',
            "\n",
            'data: {"id":"r1","choices":[{"delta":{"content":"k"},"finish_reason":"stop"}]}\n',
            "data: [DONE]\n",
        ]
        summary = consume_stream(FakeResponse(lines))
        self.assertEqual(summary["content"], "ok")
        self.assertTrue(summary["saw_done"])
        self.assertEqual(summary["finish_reason"], "stop")

    def test_run_mode_against_local_chat_and_sse_server(self) -> None:
        """Regression: the streaming response must stay open until it is consumed."""

        server = ThreadingHTTPServer(("127.0.0.1", 0), LocalChatHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base_url = f"http://127.0.0.1:{server.server_port}/v1"
        endpoint = base_url + "/chat/completions"
        try:
            for stream in (False, True):
                output = io.StringIO()
                with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                    passed = run_mode(
                        endpoint=endpoint,
                        base_url=base_url,
                        api_key="test-only",
                        model="demo",
                        prompt="hello",
                        max_tokens=8,
                        stream=stream,
                        timeout=5,
                    )
                self.assertTrue(passed, output.getvalue())
                self.assertIn("[PASS]", output.getvalue())
                if stream:
                    self.assertIn("chunks: 2", output.getvalue())
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
