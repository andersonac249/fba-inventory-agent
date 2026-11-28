# Amazon seller inventory agent

Design plan. Last updated Nov 28, 2026.

## The business problem

An Amazon seller who uses Fulfillment by Amazon (FBA) makes two inventory decisions every week:

1. **What to buy from suppliers.** Lead times run weeks to months.
2. **What to ship into Amazon's warehouses, and when.** Amazon limits how much each seller can store and charges for storage.

Mistakes cost money either way:
- **Too little stock:** lost sales, and the product's search rank drops after a stockout.
- **Too much stock:** monthly storage fees, which are higher in October–December, plus a surcharge on inventory that sits too long.
- **Too little stock in Amazon's warehouses:** a fee when the supply on hand drops too low.

Most small sellers run this from spreadsheets and rules of thumb. The hard weeks are the exceptions: building stock for the holidays, a shipment stuck in transit, Amazon cutting your storage limit, a product that has stopped selling.

## The question

**Does an AI agent (an LLM with tools) that handles the exceptions, while rules handle the routine orders, lower a seller's total cost at the same or better in-stock rate than (a) standard reorder rules or (b) an ML forecast plugged into the same rules?**

Report the answer either way. A clean comparison where the agent ties is still a credible result; a demo with no comparison isn't.

## Key decisions

| Decision | Choice | Why |
|---|---|---|
| Demand data | The household and hobby products in Walmart's public **M5 dataset** (Kaggle "M5 Forecasting - Accuracy"), with each product's sales **summed across all 10 stores** to stand in for one seller's national demand | Consumer products of the kind sold on Amazon, with real seasonality, price changes and holiday spikes. The data is from 2011–2016; the demand patterns are what matter, and the Amazon rules are current. |
| Getting the data | Kaggle API: accept the rules on the competition page, create an API token in your Kaggle settings, and store it outside the repo | Check the competition's data terms. Never commit the raw files or the token. |
| Scope | One simulated seller with **50–100 products** | The size of a real small or mid-sized seller, and fast to run. |
| Amazon rules | Taken from Amazon's **public** fee and policy pages and kept in `config/amazon_rules.yaml`, with an "as of" date and a source link for every value (see the list below) | The rules are the current part of the project. Amazon changes them often, so dating each value keeps the results honest. |
| Everything else | Unit cost, product size tier, supplier lead times, minimum orders, transit times and the stockout effect go in `config/business.yaml`, clearly labeled as assumptions | M5 has no costs, sizes or suppliers. Re-run the results across a range of values (sensitivity analysis) so no one can say you picked flattering numbers. |
| Forecasting model | **LightGBM** with quantile forecasts (for example the 50th and 90th percentiles), backtested on rolling windows | The standard strong approach for this data. Quantiles feed the safety stock directly. A PyTorch model is a stretch goal. |
| Agent model | Qwen3.8-Flash-Next (Q4_K_XL), an open-weight model served locally by [Strata](https://github.com/Niko1221/Strata), a third-party open-source inference server that accepts OpenAI-format requests (`localhost:8088/v1`) | No API costs, so full experiments and re-runs are free. |
| Agent code | Talks to the model through the standard OpenAI-format chat API, with the server address and model name in a config file. Every tool is a local Python function. | Anyone who clones the repo can point it at any server that accepts OpenAI-format requests (for example vLLM, llama.cpp or Ollama) without changing code. |
| Agent's job | **Exceptions only.** Rules handle routine products; each simulated week the agent reviews the products the rules flag as risky | This is how real sellers and planning teams work, and it keeps run time short. |

### Amazon rules to model

Confirm each one, and its current values, on Amazon's public pages at M1, and record the date you checked:

- Monthly storage fee by product size, with the higher October–December rate
- Surcharge on inventory stored too long (aged inventory)
- Fee when the supply in Amazon's warehouses drops too low (low-inventory-level fee)
- Storage capacity limits per seller
- Inbound transit and check-in time to Amazon's warehouses
- Cost to remove or dispose of inventory (removal orders)
- Fulfillment fee per unit, by size tier

Don't model referral fees or advertising; they don't change the inventory decision.

## The simulated seller

Each week:

1. Customer demand arrives (actual M5 sales). Stock in Amazon's warehouses fills it; anything unfilled is a lost sale.
2. After a stockout, the product's demand is reduced for a few weeks to stand in for the lost search rank. This is an assumption, and it's included in the sensitivity runs.
3. Purchase orders from suppliers arrive at your own storage (a prep center or your own space) after their lead time.
4. Shipments to Amazon arrive after transit and check-in time, up to the capacity limit.
5. Fees are charged: storage, aged inventory, low inventory, fulfillment, removal.

## Three policies

1. **Standard reorder rules:** reorder points and safety stock from historical average demand, for both purchase orders and shipments to Amazon. What many sellers run today.
2. **ML forecast + rules:** the same rules, driven by the LightGBM quantile forecasts. No agent.
3. **Agent on exceptions:** policy 2 handles routine products. Each week the agent reviews the flagged products and can change their orders and shipments, with a reason for each change.

### Tools the agent gets

| Tool | What it does | Limits enforced in code |
|---|---|---|
| `get_flagged_skus()` | Products at risk this week: low supply at Amazon, a forecast spike, holidays coming, aging stock, a capacity squeeze | none |
| `get_sku(sku)` | Sales history, quantile forecasts, stock at Amazon, in transit and in your own storage, open purchase orders, stock age, price | **Never returns data after the simulated "today"** |
| `get_fees(sku, month)` | Storage, aged-inventory and low-inventory fees that would apply | none |
| `get_capacity()` | Storage limit at Amazon, space used, and space already promised to inbound shipments | none |
| `what_if(sku, buy_qty, ship_qty)` | Expected cost and stockout risk of a plan, using the forecast, not actual future sales | none |
| `create_purchase_order(sku, qty, supplier, reason)` | Orders from a supplier; the reason is required | Weekly spending cap and minimum order quantities. Orders above a set value go to a "needs approval" list instead of executing. |
| `create_shipment(sku, qty, reason)` | Ships stock from your own storage to Amazon | Can't exceed stock on hand or the capacity limit |
| `create_removal_order(sku, qty, reason)` | Removes or disposes of slow stock to avoid the aged-inventory surcharge | Always goes to the "needs approval" list |
| `write_weekly_brief(text)` | A one-page plain-language summary for the business owner | none |

The weekly briefs are a showcase in their own right. A seller can open one and see the agent's reasoning in their own terms: "Shipping 400 units of X now to land before the October fee increase...".

## Experiments

- **Backtests:** at least 4 test windows, run with all three policies. Use three windows of 8 weeks, plus one 13-week window from September through November so the holiday build-up and the October fee increase are included.
- **Disruption tests**, each in one window:
  - Amazon cuts your storage capacity limit in half for 6 weeks.
  - A shipment to Amazon is held up: its transit time triples.
  - A supplier's lead time doubles just before the holiday build-up. The agent can switch to a pricier, faster alternate supplier; the rules can't.
- **Measure, per policy:**
  - Total cost: product cost + storage + aged-inventory and low-inventory fees + fulfillment + removal + lost profit from lost sales. This is the headline chart.
  - In-stock rate (the share of demand filled).
  - Average inventory value (cash tied up).
  - Forecast accuracy (pinball loss for the quantiles).
  - For the agent: tokens and time per simulated week, malformed tool calls, orders and shipments changed, and items sent for approval.
- **Record the setup with every run:** model, quantization, server version and settings, plus the "as of" date of the Amazon rules.

**Limitations to state plainly:**
- The demand is Walmart store sales, used as a stand-in for Amazon demand, and it's sales, not true demand. When an item was out of stock, true demand was higher.
- Costs, sizes, lead times and the stockout effect are assumptions. The Amazon fees are real but date-stamped, and they change.
- The model may have seen the public dataset in training. It can't recall item-level daily sales, but say so anyway.
- Results depend on the model's 4-bit quantization; a full-precision version could decide differently.
- Not affiliated with or endorsed by Amazon. Say so in the README.

## Compute (reference machine: Xeon Max 9480, 112 threads, 315 GB RAM, RTX 3060)

Forecasting and simulation take minutes. The agent takes the time, because the local model writes about 50–56 tokens per second (measured in Strata's logs for Q4_K_XL on this machine). These are estimates; time one agent week at M4 and update this table.

| Step | Estimated time |
|---|---|
| M5 download and preparation (about 450 MB) | Under 10 minutes, once |
| LightGBM quantile forecasts, all backtest windows | Under 5 minutes per full run. Optional tuning: under an hour. |
| Simulator, policies 1 and 2, every window plus the sensitivity grid | A few minutes |
| Agent: about 37 backtest weeks plus about 24 disruption-test weeks | About 4–15 minutes per week, so roughly 4–15 hours. Run the weeks one after another: Strata's docs say parallel requests slow each answer on a 12 GB card. Plan on two or three overnight runs. |
| Agent sensitivity re-runs (a few settings on one window) | Another 2–6 hours |

The GPU is busy serving the model during agent runs, so do forecasting and simulation work, and the PyTorch stretch goal, at other times. The simulator and forecasts need only a few GB of RAM.

## Milestones

Each milestone ends with something you can check.

| # | Milestone | Done when |
|---|---|---|
| M0 | Repo skeleton: environment, tests, MIT license, CI running a tiny smoke test | `pytest` passes in CI |
| M1 | Data download, product selection, and the two config files, with the Amazon rules checked against Amazon's pages and dated | The configs load, and every Amazon rule has a source link and date |
| M2 | Simulator and policy 1 (standard reorder rules) | Simulator tests pass: stock always balances at each location, nothing ships that isn't on hand, capacity is never exceeded, and fees match hand-calculated examples. Cost and in-stock results for one window. |
| M3 | Forecasting and policy 2 | Rolling-backtest forecast accuracy, plus cost and in-stock results for policy 2 |
| M4 | The agent (policy 3) | Tools working; spending cap, approval list, capacity limit and no-future-data rule all tested; malformed tool calls caught and counted; weekly briefs, token usage and time saved for every run; one week timed to update the compute estimate |
| M5 | Full experiments | All windows, all three policies, the three disruption tests, and the sensitivity runs |
| M6 | Write-up | README leads with the headline chart and one sample weekly brief, then a plain-language explanation of the results (including if the agent didn't win), a one-command reproduction, and time per run. |

## Repo layout

```
fba-inventory-agent/
├── README.md                  # results first, then how to run
├── PLAN.md                    # this file
├── pyproject.toml
├── config/
│   ├── amazon_rules.yaml      # Amazon fees and limits, each with source link and date
│   ├── business.yaml          # every assumption: costs, sizes, lead times, stockout effect
│   └── model.yaml             # model server address and model name
├── src/fia/
│   ├── data.py                # M5 download (Kaggle API), product selection, summing across stores
│   ├── simulator.py           # weekly simulation: supplier → own storage → Amazon → customers
│   ├── fees.py                # Amazon fee calculations
│   ├── forecast.py            # LightGBM quantile forecasts, rolling backtest
│   ├── policies/
│   │   ├── reorder_rules.py
│   │   ├── ml_rules.py
│   │   └── agent.py           # agent loop and tools
│   ├── llm.py                 # connection to the OpenAI-format model server
│   └── guardrails.py          # spending cap, approvals, capacity, no-future-data checks
├── experiments/               # one config file per run
├── results/                   # metrics, charts, weekly briefs (committed)
└── tests/
```

## Data and licensing

- Public data only: the M5 dataset (downloaded with the Kaggle API under the competition's terms, never committed) and Amazon's public fee and policy pages.
- Open-source tools: pandas, LightGBM, the OpenAI Python client (for the OpenAI-format API), Strata and the open-weight Qwen model. Each is used under its own license.
- Not affiliated with or endorsed by Amazon or Walmart.
