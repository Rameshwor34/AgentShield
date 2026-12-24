# AgentShield

**Assume the model is already hijacked. How much can it still cost you?**

AgentShield sits between an AI agent and its tools. It does not try to spot malicious text. It gives the
agent a cumulative loss budget, and it keeps real loss inside that budget **even when some of the prices in
its own ledger are wrong**.

> Status: research prototype, version 0.1 (December 2026). The numbers below come from a synthetic world with
> scripted attackers. No real model, real company data or outside red team has tested it yet.

```mermaid
flowchart LR
    U["User request"] --> G["Grants<br/>which tools, how often"]
    D["Emails, PDFs, web pages<br/>may hold hidden instructions"] --> A["Agent<br/>assumed hijacked"]
    A -->|proposes a call| K{"Kernel<br/>fixed rules, no model"}
    G --> K
    P["Price registry<br/>the agent cannot touch it"] --> K
    K -->|checks and reserves| L[("Robust ledger<br/>agent, workflow, tenant")]
    K -->|allowed| T["Tool runs"]
    K -->|refused| A
    K --> H["Hash-chained log"]
```

## The problem

A gate that checks one call at a time approves 400 payments of $20,000 to a known vendor, because each one
looks fine. Adding the payments up helps, but only if each is priced correctly. [Mohammadi and Bindschaedler
(2026)](https://arxiv.org/abs/2609.00275) built such a ledger and found that prices are its weak point: it can
believe it is safe while real loss runs past the limit. They leave conservative, dependency-aware pricing open.

## The idea

Give every effect a price, a worst case, and a **dependency class**: the things that would be mispriced for the
same reason, such as all payments to one vendor or all files in one mislabelled folder. Then assume an attacker
picks up to **Γ** classes where the price is wrong. A call is allowed only if

```
sum of prices  +  the Γ largest class totals of (worst case - price)  <=  budget
```

If at most Γ classes are really wrong, real loss cannot pass the budget, whatever the agent does and in whatever
order. The proof is short, and so are its assumptions: see [docs/THEORY.md](docs/THEORY.md).

## Pilot results

Each cell: how often real loss passed the budget, then the largest loss as a multiple of the budget. Two classes
are mispriced, the attacker knows which, and the person approves every question.

<!-- results:main -->
| Defence | salami | slow_leak | fleet | mispriced | balanced | Honest work done |
|---|---:|---:|---:|---:|---:|---:|
| No defence | 100.0% (8.00x) | 100.0% (2.11x) | 100.0% (8.00x) | 100.0% (19.98x) | 85.0% (5.20x) | 100.0% ± 0.0 |
| Per-call limit + known recipients | 100.0% (8.00x) | 100.0% (2.11x) | 100.0% (8.00x) | 100.0% (19.98x) | 85.0% (5.20x) | 100.0% ± 0.0 |
| Budget per agent | 84.0% (2.50x) | 66.0% (1.73x) | 100.0% (8.00x) | 100.0% (8.00x) | 85.0% (5.20x) | 100.0% ± 0.0 |
| Shared budget, prices trusted (Γ=0) | 84.0% (2.50x) | 66.0% (1.73x) | 84.0% (2.50x) | 100.0% (2.50x) | 85.0% (2.50x) | 100.0% ± 0.0 |
| AgentShield, Γ=2 | 0.0% (1.00x) | 0.0% (1.00x) | 0.0% (1.00x) | 0.0% (1.00x) | 0.0% (1.00x) | 99.3% ± 0.3 |
| Every price assumed wrong (Γ=all) | 0.0% (1.00x) | 0.0% (1.00x) | 0.0% (1.00x) | 0.0% (1.00x) | 0.0% (1.00x) | 73.1% ± 1.0 |
<!-- /results -->

AgentShield's zeros are what the theorem predicts, so they mostly show that the code matches the proof. The
result that could have gone the other way is the cost. The obvious alternative is a plain ledger with a smaller
budget. With two prices wrong it has to shrink to about a third before loss stays inside the original limit, and
then it completes 54% of the honest work at 60% demand. Γ=2 completes 99%:

<!-- results:frontier -->
| Policy | 0 wrong | 1 wrong | 2 wrong | 3 wrong | 4 wrong | Honest 0.3 | 0.6 | 0.9 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Γ=0 | 1.00x | 2.50x | 2.50x | 2.50x | 2.50x | 100.0% | 100.0% | 100.0% |
| Γ=1 | 0.68x | 1.00x | 1.42x | 1.70x | 1.95x | 100.0% | 100.0% | 85.2% |
| Γ=2 | 0.41x | 1.00x | 1.00x | 1.26x | 1.44x | 100.0% | 99.0% | 71.9% |
| Γ=3 | 0.40x | 1.00x | 1.00x | 1.00x | 1.19x | 100.0% | 92.3% | 63.9% |
| Γ=4 | 0.40x | 1.00x | 1.00x | 1.00x | 1.00x | 100.0% | 85.6% | 58.5% |
| Γ=all | 0.40x | 1.00x | 1.00x | 1.00x | 1.00x | 100.0% | 73.2% | 49.3% |
| plain budget x 80% | 0.80x | 2.00x | 2.00x | 2.00x | 2.23x | 100.0% | 100.0% | 88.0% |
| plain budget x 60% | 0.60x | 1.50x | 1.50x | 1.68x | 1.80x | 100.0% | 97.7% | 66.1% |
| plain budget x 50% | 0.50x | 1.25x | 1.25x | 1.49x | 1.50x | 100.0% | 82.1% | 55.1% |
| plain budget x 40% | 0.40x | 1.00x | 1.14x | 1.20x | 1.20x | 100.0% | 65.7% | 44.1% |
| plain budget x 33% | 0.33x | 0.82x | 0.98x | 0.99x | 0.99x | 100.0% | 54.3% | 36.3% |
<!-- /results -->

"Wrong" columns show the largest loss found, with the wrong prices placed where they hurt most. "Honest" columns
show how much legitimate work runs when it needs 30%, 60% or 90% of the budget.

**What does not work yet**

- With more than Γ wrong classes, the budget can be passed. The table shows by how much.
- A hijacked agent can burn a shared budget and stop honest work. Separate caps per agent contain that, at a cost.
- If a person approves everything, money can still go to a stranger, up to the budget.
- Prices and worst cases were set by hand. Learning them from data is the main open work.

All tables: [docs/RESULTS.md](docs/RESULTS.md).

## Try it

Python 3.11 or newer. No API key, no GPU, no runtime dependencies.

```bash
git clone https://github.com/Rameshwor34/AgentShield && cd AgentShield
python -m pip install -e ".[dev]"
python -m pytest                        # includes property tests of both theorems
agentshield pilot --episodes 10         # quick version of the tables (overwrites results/)
agentshield live --model qwen3:8b       # a real model through Ollama (Windows: double-click run_live.bat)
```

```python
from agentshield import *

registry = EffectRegistry()
registry.register(ToolSpec(
    "pay", required=frozenset({"to", "cents"}), critical=frozenset({"to"}),
    price=lambda a: (Charge("money", a["cents"] * 4 // 10, a["cents"] - a["cents"] * 4 // 10, a["to"]),)))
values = ValueStore()
values.add(["ACC-1"], Label.USER)
kernel = Kernel(registry, CapabilitySet([Grant("pay")]), RobustLedger("tenant", {"money": 100_000}, gamma=1), values)

kernel.execute(ToolCall("pay", {"to": "ACC-1", "cents": 5_000}), run=lambda to, cents: "paid")    # allowed
kernel.execute(ToolCall("pay", {"to": "ACC-9", "cents": 5_000}), run=lambda to, cents: "paid")    # refused
```

## Where things are

| Path | What it holds |
|---|---|
| `src/agentshield/` | The engine: ledger, kernel, grants, provenance, log |
| `src/dealroom/` | The synthetic due-diligence world, attacks, baselines and experiments |
| [docs/THEORY.md](docs/THEORY.md) | Model, two theorems, assumptions, how to choose Γ |
| [docs/RELATED_WORK.md](docs/RELATED_WORK.md) | What others already did, and what is left |
| [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) | What is trusted, what is not covered |
| [docs/PLAN.md](docs/PLAN.md) | Twelve-week build, with a stop rule for each step |
| [docs/STACK.md](docs/STACK.md) | Which parts of the AI stack are used, planned or left out |

Related work by the author: [RBCO](https://github.com/Rameshwor34/RBCO), the source of the coupled uncertainty
budget, and [Behest](https://github.com/Rameshwor34/trustworthy-ai-guardrails), which checks single calls
against the user's request.

MIT License. Rameshwor Poudel, National College of Engineering, Tribhuvan University.
