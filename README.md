# fba-inventory-agent

Inventory planning for a simulated Amazon FBA seller. Demand forecasts drive routine
purchasing and shipments to Amazon's warehouses, and an LLM agent handles the exceptions
under Amazon's storage fees and capacity limits, with spending guardrails and owner approvals.
It is compared against standard reorder rules on total cost and in-stock rate.

**Status:** early development. See [PLAN.md](PLAN.md) for the design and milestones.

The agent runs on a locally hosted open-weight model (Qwen3.8-Flash-Next) served by
[Strata](https://github.com/Niko1221/Strata), a third-party open-source inference server. Any server that
accepts OpenAI-format chat requests works; set it in `config/model.yaml`.

Not affiliated with or endorsed by Amazon. Built on my own time and hardware, with Claude Code.

## Development

```
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
```
