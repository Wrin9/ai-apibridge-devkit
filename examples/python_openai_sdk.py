#!/usr/bin/env python3
"""Send one chat completion through AI API Bridge using the OpenAI Python SDK."""

from __future__ import annotations

import os

from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("AI_API_BRIDGE_BASE_URL", "https://api.ai-apibridge.org/v1"),
    api_key=os.environ["AI_API_BRIDGE_API_KEY"],
)

response = client.chat.completions.create(
    model=os.environ.get("AI_API_BRIDGE_MODEL", "deepseek-v4.1-flash"),
    messages=[
        {"role": "system", "content": "Answer briefly and directly."},
        {"role": "user", "content": "Reply with the word: ok"},
    ],
    max_tokens=16,
)
print(response.choices[0].message.content)
