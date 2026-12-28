#!/usr/bin/env python3
"""Build a normalized pricing snapshot from AI API Bridge's public catalog.

Uses only the Python standard library so the same command works locally and in CI.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

DEFAULT_URL = "https://ai-apibridge.org/api/pricing"
USER_AGENT = "ai-apibridge-devkit/1.0 (+https://github.com/Wrin9/ai-apibridge-devkit)"
UTM = "utm_source=devkit&utm_medium=github&utm_campaign=price_explorer"

NUMBER = r"[0-9]*\.?[0-9]+"
TIER_RE = re.compile(r'tier\("([^"]+)",\s*([^)]+)\)')


def fetch_json(url: str, timeout: int = 30) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = response.read().decode("utf-8")
    data = json.loads(payload)
    if not isinstance(data, dict) or not isinstance(data.get("data"), list):
        raise ValueError("Unexpected pricing response: missing data list")
    return data


def parse_base_rates(billing_expr: str | None) -> dict[str, Any]:
    """Extract the first tier's base input/output coefficients.

    The catalog stores USD-per-million-token coefficients in expressions such as:
      tier("standard", p * 2 + cr * 0.1 + c * 10)
      len <= 272000 ? tier("0_272k", p * 2 + ... + c * 10) : ...

    Group multipliers, cache rates and context-length branches are intentionally
    excluded from these base fields. The UI labels them accordingly.
    """

    if not billing_expr:
        return {
            "rate_tier": None,
            "base_input_per_million": None,
            "base_output_per_million": None,
        }

    match = TIER_RE.search(billing_expr)
    if not match:
        return {
            "rate_tier": None,
            "base_input_per_million": None,
            "base_output_per_million": None,
        }

    tier, args = match.groups()
    input_match = re.search(r"(?<![A-Za-z0-9_])p\s*\*\s*(" + NUMBER + r")", args)
    output_match = re.search(r"(?<![A-Za-z0-9_])c\s*\*\s*(" + NUMBER + r")", args)

    return {
        "rate_tier": tier,
        "base_input_per_million": float(input_match.group(1)) if input_match else None,
        "base_output_per_million": float(output_match.group(1)) if output_match else None,
    }


def build_snapshot(raw: dict[str, Any], fetched_at: str | None = None) -> dict[str, Any]:
    rows = raw["data"]
    vendor_names = {
        vendor.get("id"): vendor.get("name", str(vendor.get("id")))
        for vendor in raw.get("vendors", [])
    }
    endpoint_formats = sorted((raw.get("supported_endpoint") or {}).keys())
    route_groups = sorted(
        {group for row in rows for group in (row.get("enable_groups") or [])}
    )
    ordered_names = []
    for section in ("recommended", "tokens", "requests"):
        for name in (raw.get("model_order") or {}).get(section, []):
            if name not in ordered_names:
                ordered_names.append(name)

    by_name = {row["model_name"]: row for row in rows}
    sorted_rows = [by_name[name] for name in ordered_names if name in by_name]
    sorted_rows.extend(row for row in rows if row["model_name"] not in ordered_names)

    models = []
    for row in sorted_rows:
        name = row["model_name"]
        base_rates = parse_base_rates(row.get("billing_expr"))
        model_url = (
            "https://ai-apibridge.org/pricing?search="
            + quote(name, safe="")
            + "&"
            + UTM
        )
        models.append(
            {
                "name": name,
                "description": row.get("description") or "",
                "vendor": vendor_names.get(row.get("vendor_id"), "Other"),
                "vendor_id": row.get("vendor_id"),
                "tags": [
                    tag.strip()
                    for tag in str(row.get("tags") or "").split(",")
                    if tag.strip()
                ],
                "groups": list(row.get("enable_groups") or []),
                "endpoints": list(row.get("supported_endpoint_types") or []),
                "billing_mode": row.get("billing_mode"),
                "billing_expr": row.get("billing_expr"),
                "model_price": row.get("model_price"),
                "quota_type": row.get("quota_type"),
                "market_url": model_url,
                **base_rates,
            }
        )

    return {
        "brand": "AI API Bridge",
        "title": "AI API Bridge public pricing snapshot",
        "source_url": DEFAULT_URL,
        "fetched_at": fetched_at
        or datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "rate_note": (
            "Base input/output coefficients in USD per 1M tokens before group "
            "multiplier, cache, image/audio, and context-length adjustments."
        ),
        "stats": {
            "models": len(models),
            "vendors": len({row.get("vendor_id") for row in rows}),
            "route_groups": len(route_groups),
            "endpoint_formats": len(endpoint_formats),
        },
        "endpoint_formats": endpoint_formats,
        "route_groups": route_groups,
        "models": models,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_URL, help="Public pricing API URL")
    parser.add_argument(
        "--out",
        default="docs/prices.json",
        help="Output path, relative to the current directory or absolute",
    )
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args()

    try:
        raw = fetch_json(args.url, timeout=args.timeout)
        snapshot = build_snapshot(raw)
    except Exception as exc:  # pragma: no cover - CLI error path
        print(f"snapshot failed: {exc}", file=sys.stderr)
        return 1

    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    stats = snapshot["stats"]
    print(
        f"wrote {output} · {stats['models']} models · {stats['vendors']} vendors · "
        f"{stats['route_groups']} route groups · {stats['endpoint_formats']} endpoint formats"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
