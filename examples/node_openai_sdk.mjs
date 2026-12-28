// Send one chat completion through AI API Bridge using the OpenAI Node SDK.
// Run: npm install openai && node node_openai_sdk.mjs

import OpenAI from "openai";

const client = new OpenAI({
  baseURL:
    process.env.AI_API_BRIDGE_BASE_URL ?? "https://api.ai-apibridge.org/v1",
  apiKey: process.env.AI_API_BRIDGE_API_KEY,
});

const response = await client.chat.completions.create({
  model: process.env.AI_API_BRIDGE_MODEL ?? "deepseek-v4.1-flash",
  messages: [
    { role: "system", content: "Answer briefly and directly." },
    { role: "user", content: "Reply with the word: ok" },
  ],
  max_tokens: 16,
});

console.log(response.choices[0].message.content);
