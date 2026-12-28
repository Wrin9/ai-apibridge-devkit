# AI API Bridge Developer Kit

<p align="center">
  <img src="docs/logo.png" width="112" alt="AI API Bridge logo" />
</p>

<p align="center">
  <strong>One OpenAI-compatible endpoint. 42 listed models. A public model-price market.</strong><br />
  <a href="https://wrin9.github.io/ai-apibridge-devkit/">Developer portal</a> ·
  <a href="https://ai-apibridge.org/?utm_source=devkit&utm_medium=github_repo&utm_campaign=readme_hero">Official site</a> ·
  <a href="https://ai-apibridge.org/pricing?utm_source=devkit&utm_medium=github_repo&utm_campaign=readme_prices">Live model market</a> ·
  <a href="https://ai-apibridge.org/docs?page=agent-setup&utm_source=devkit&utm_medium=github_repo&utm_campaign=readme_agents">Agent setup guide</a>
</p>

**Launch write-up:** [Making an LLM API price catalog inspectable](https://dev.to/aiapibridge/making-an-llm-api-price-catalog-inspectable-42-models-14-route-groups-and-a-smoke-test-3mg9)
on Dev.to covers the snapshot design, the base-rate versus route-rate distinction, and the
smoke test. The post carries Dev.to's "Fully Autonomous" AI disclosure label.

AI API Bridge is an independent third-party AI API gateway. This repository is a small,
transparent developer kit for people evaluating it:

- A normalized, dated snapshot of the public model catalog and base token rates.
- A single-file smoke test for ordinary and streaming chat completions.
- Python and Node examples using the OpenAI SDK.
- A static price explorer published with GitHub Pages.

The public catalog snapshot in this repository was last generated on **2026-12-28** from
[`https://ai-apibridge.org/api/pricing`](https://ai-apibridge.org/api/pricing). It reported:

| Models | Model vendors | Route groups | Endpoint formats |
| ---: | ---: | ---: | ---: |
| 42 | 9 | 14 | 6 |

> Model and vendor names are trademarks of their respective owners. AI API Bridge is not
> affiliated with or endorsed by them. Pricing, model availability, limits, data handling, and
> payment terms can change; confirm them on the official site before sending production traffic.

## Quickstart

### 1. Get a key

Create and verify an account in the [AI API Bridge console](https://ai-apibridge.org/?utm_source=devkit&utm_medium=github_repo&utm_campaign=readme_register),
then create an API key. The OpenAI-compatible base URL is:

```text
https://api.ai-apibridge.org/v1
```

### 2. Test chat and streaming

The smoke test needs Python 3.10+ and no third-party packages.

```bash
git clone https://github.com/Wrin9/ai-apibridge-devkit.git
cd ai-apibridge-devkit
export AI_API_BRIDGE_API_KEY="YOUR_API_KEY"
python3 tools/smoke_test.py --model deepseek-v4.1-flash --mode both
```

`--mode both` sends one non-streaming request and one SSE streaming request. It prints the
assistant reply, timing, and any request ID returned by the gateway. The API key is never
printed. To inspect the request first:

```bash
python3 tools/smoke_test.py --model deepseek-v4.1-flash --mode both --dry-run
```

The script validates the two chat request shapes only. It does not substitute for testing
tools, JSON mode, structured outputs, long context, images, retries, or your own SDK version.

### 3. Use an SDK

The examples read `AI_API_BRIDGE_API_KEY`; the base URL and model have defaults.

```bash
python3 -m pip install openai
export AI_API_BRIDGE_API_KEY="YOUR_API_KEY"
python3 examples/python_openai_sdk.py
```

```bash
npm install openai
export AI_API_BRIDGE_API_KEY="YOUR_API_KEY"
node examples/node_openai_sdk.mjs
```

The model IDs, endpoint formats, and prices available to your key may vary by route group and
account. Check the [live model market](https://ai-apibridge.org/pricing?utm_source=devkit&utm_medium=github_repo&utm_campaign=readme_model_picker)
before changing your default model.

## Price explorer

The static portal in [`docs/`](docs/) renders all 42 rows from `docs/prices.json` and includes
search, per-model links to the official market, and a base-rate comparison.

- Portal: <https://wrin9.github.io/ai-apibridge-devkit/>
- Raw snapshot: [`docs/prices.json`](docs/prices.json)

Each row includes:

- `name`, `description`, `vendor`, `tags`
- `groups`: route groups in which the model is listed
- `endpoints`: endpoint format IDs from the public catalog
- `rate_tier`: the first/standard tier represented by the base coefficient
- `base_input_per_million`, `base_output_per_million`
- `billing_expr`: the original public billing expression

**Important reading note.** The input/output columns are base coefficients in USD per 1M
tokens. They do **not** include the selected route group's multiplier, cache read/write rates,
image or audio charges, or higher context-length branches. One model
(`gemini-4-helium`) currently has no published base coefficient and is shown as “See site”.
Always use the official market and your usage logs as the billing reference.

Refresh the snapshot:

```bash
python3 tools/snapshot.py --out docs/prices.json
```

## What the public catalog currently lists

At snapshot time, the catalog listed endpoint formats for:

`openai`, `openai-response`, `openai-response-compact`, `openai-alpha-search`, `anthropic`,
and `gemini`.

The public endpoint map describes:

| Format | Method | Path |
| --- | --- | --- |
| OpenAI Chat Completions | POST | `/v1/chat/completions` |
| OpenAI Responses | POST | `/v1/responses` |
| OpenAI Responses compact | POST | `/v1/responses/compact` |
| Anthropic Messages | POST | `/v1/messages` |
| Gemini generateContent | POST | `/v1beta/models/{model}:generateContent` |
| OpenAI alpha search | POST | `/v1/alpha/search` |

This is a description of what the public catalog advertises per model, not a claim that every
feature works identically to a first-party API. Verify the specific endpoint and parameters
you depend on with the exact SDK or client you plan to ship.

## Repository layout

```text
.
├── docs/                     GitHub Pages portal + generated price snapshot
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   └── prices.json
├── examples/
│   ├── python_openai_sdk.py
│   └── node_openai_sdk.mjs
├── tests/
│   ├── test_snapshot.py
│   └── test_smoke_test.py
└── tools/
    ├── snapshot.py
    └── smoke_test.py
```

## Local development

Run the tests with only the standard library:

```bash
python3 -m unittest discover -s tests -v
```

Preview the portal:

```bash
cd docs
python3 -m http.server 8000
```

Then open <http://127.0.0.1:8000/>. The page fetches `prices.json` relative to itself, so open
it through a local server rather than directly as a `file://` page.

## Data source and refresh

`tools/snapshot.py` calls the public catalog endpoint and writes a deterministic normalized
snapshot. It does not need an API key and does not send prompts. To refresh the hosted page:

```bash
python3 tools/snapshot.py --out docs/prices.json
git add docs/prices.json
git commit -m "chore: refresh public model price snapshot"
git push
```

If the upstream response shape changes, the script exits non-zero instead of publishing a
partial snapshot. The portal keeps the last committed snapshot until a new run succeeds.

## Notes on responsible use

- Do not submit someone else's API key to the smoke test.
- Do not publish generated reviews, testimonials, customer counts, or benchmark claims without
  real evidence.
- Check the official terms, privacy policy, and current model list before routing sensitive or
  production workloads.
- When posting in communities, disclose your relationship to the product and follow each
  community's rules.

## License

The code and original documentation in this repository are available under the MIT License.
The AI API Bridge name, logo, and upstream public catalog data remain the property of their
respective owners.
