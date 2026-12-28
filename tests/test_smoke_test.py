"""Unit tests for the chat smoke test; no network calls."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.smoke_test import SmokeError, build_request, summarize_chat  # noqa: E402


class FakeResponse:
    def __init__(self, lines: list[str]) -> None:
        self._lines = [line.encode("utf-8") for line in lines]

    def __iter__(self):
        return iter(self._lines)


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


if __name__ == "__main__":
    unittest.main()
