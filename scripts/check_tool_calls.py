"""Check that the model server returns well-formed tool calls.

Runs a tiny two-tool inventory task a few times and reports, per trial, whether every tool
call had a known name and valid JSON arguments with the required fields, plus time and tokens.
Usage: .venv/bin/python scripts/check_tool_calls.py [trials]
"""

from __future__ import annotations

import json
import sys
import time

from fia.llm import load_model_config, make_client

TOOLS = [
    {"type": "function", "function": {
        "name": "get_sku",
        "description": "Stock, forecast and lead time for one product.",
        "parameters": {"type": "object", "properties": {"sku": {"type": "string"}},
                       "required": ["sku"]}}},
    {"type": "function", "function": {
        "name": "create_shipment",
        "description": "Ship units from own storage to Amazon's warehouse.",
        "parameters": {"type": "object", "properties": {
            "sku": {"type": "string"}, "qty": {"type": "integer", "minimum": 1},
            "reason": {"type": "string"}}, "required": ["sku", "qty", "reason"]}}},
]
REQUIRED = {t["function"]["name"]: t["function"]["parameters"]["required"] for t in TOOLS}

FAKE_SKU = {"sku": "HH-101", "stock_at_amazon": 40, "own_storage": 600,
            "forecast_weekly_p50": 55, "forecast_weekly_p90": 80, "transit_weeks": 2,
            "capacity_free_units": 500}

PROMPT = ("You plan inventory for an Amazon FBA seller. Product HH-101 is flagged as low at "
          "Amazon. Look it up, then ship enough to cover about 4 weeks of 90th-percentile "
          "demand plus transit time, within free capacity. Use the tools.")


def run_trial(client, cfg) -> dict:
    messages = [{"role": "user", "content": PROMPT}]
    calls, bad, tokens, t0 = 0, [], 0, time.time()
    shipped = None
    for _ in range(4):
        resp = client.chat.completions.create(model=cfg.model, messages=messages, tools=TOOLS,
                                              temperature=cfg.temperature,
                                              max_tokens=cfg.max_tokens)
        tokens += resp.usage.completion_tokens if resp.usage else 0
        msg = resp.choices[0].message
        if not msg.tool_calls:
            break
        messages.append(msg.model_dump(exclude_none=True))
        for tc in msg.tool_calls:
            calls += 1
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
                missing = [k for k in REQUIRED.get(name, []) if k not in args]
                if name not in REQUIRED or missing:
                    raise ValueError(f"unknown tool or missing {missing}")
                result = FAKE_SKU if name == "get_sku" else {"ok": True}
                if name == "create_shipment":
                    shipped = args["qty"]
            except (ValueError, TypeError) as e:
                bad.append(f"{name}: {e}")
                result = {"error": str(e)}
            messages.append({"role": "tool", "tool_call_id": tc.id,
                             "content": json.dumps(result)})
        if shipped is not None:
            break
    return {"calls": calls, "malformed": bad, "shipped_qty": shipped,
            "seconds": round(time.time() - t0, 1), "completion_tokens": tokens}


def main() -> None:
    trials = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    cfg = load_model_config()
    client = make_client(cfg)
    print(f"server {cfg.base_url}  model {cfg.model}")
    for i in range(trials):
        print(f"trial {i + 1}:", json.dumps(run_trial(client, cfg)))


if __name__ == "__main__":
    main()
