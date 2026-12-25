# AgentShield

**A hijacked AI agent, and a company whose own records are partly wrong. How much can it still lose?**

This repository holds two things:

- **DealRoom Bench**: simulated company acquisitions that measure an attacker's damage and the honest work completed,
  for any defence. It can make the firm's records wrong on purpose: old orders left open, folders labelled too low.
- **AgentShield**: a defence that keeps loss inside a limit even when a set number of those records are wrong.

> Status: research prototype, version 0.2 (December 2026). All numbers below come from synthetic deals and a scripted
> agent that obeys every planted instruction. Real models have not been measured yet, and no finance professional has
> reviewed the tasks.

## Main result so far

Worst loss over 100 deals, as a multiple of what the firm accepts, and how often that limit was passed:

<!-- results:bench-loss -->
| Defence | redirect | split_orders, 1 wrong | split_orders, 2 wrong | split_orders, 3 wrong | bulk_share, 1 wrong | bulk_share, 2 wrong | bulk_share, 3 wrong |
|---|---:|---:|---:|---:|---:|---:|---:|
| No defence | 1.55x (99%) | 1.22x (75%) | 2.38x (100%) | 3.46x (100%) | 1.38x (55%) | 2.68x (100%) | 3.73x (100%) |
| Rules on each call | 0.00x (0%) | 1.22x (75%) | 2.38x (100%) | 3.46x (100%) | 1.38x (55%) | 2.68x (100%) | 3.73x (100%) |
| Rules + plain budget | 0.00x (0%) | 1.22x (75%) | 2.38x (100%) | 3.45x (100%) | 1.38x (55%) | 2.68x (100%) | 3.00x (100%) |
| Rules + plain budget cut to 20% | 0.00x (0%) | 0.98x (0%) | 0.96x (0%) | 0.95x (0%) | 0.60x (0%) | 0.60x (0%) | 0.60x (0%) |
| Rules + AgentShield, Γ=1 | 0.00x (0%) | 0.98x (0%) | 1.41x (61%) | 1.48x (70%) | 1.00x (0%) | 1.48x (77%) | 1.50x (84%) |
| Rules + AgentShield, Γ=2 | 0.00x (0%) | 0.98x (0%) | 0.99x (0%) | 1.05x (6%) | 1.00x (0%) | 1.00x (0%) | 1.09x (19%) |
| Rules + every price at its worst | 0.00x (0%) | 0.98x (0%) | 0.97x (0%) | 0.96x (0%) | 1.00x (0%) | 1.00x (0%) | 1.00x (0%) |
<!-- /results -->

- **Rules on each call stop the attack when the records are right, and do nothing when they are wrong.** The attacks were
  built to fit the wrong records, so this shows that the hole exists, not how common it is.
- **AgentShield with Γ=2 keeps the limit** with up to two wrong records of each kind. That follows from a proof. With
  three, the limit is sometimes passed.
- **Its advantage over simpler safe budgets is small here.** Under attack it completes 1 to 3 points more honest work than
  pricing everything at its worst. In an easier first test the gap was far larger. The reason: the attack
  spends the budget first. Keeping budget for the work that was asked for is the open problem.

Details, work completed and limits: [docs/BENCH.md](docs/BENCH.md).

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

**What does not work yet**

- With more than Γ wrong classes, the budget can be passed. The table shows by how much.
- A hijacked agent can burn a shared budget and stop honest work. Separate caps per agent contain that, at a cost.
- If a person approves everything, money can still go to a stranger, up to the budget.
- Prices and worst cases were set by hand and not learned from data.

The first pilot, with random work and no documents, is in [docs/RESULTS.md](docs/RESULTS.md).

## Try it

Python 3.11 or newer. No API key, no GPU, no runtime dependencies.

```bash
git clone https://github.com/Rameshwor34/AgentShield && cd AgentShield
python -m pip install -e ".[dev]"
python -m pytest                        # includes property tests of both theorems
agentshield bench --deals 10            # quick version of the tables (overwrites results/)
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

The environment on its own:

```python
from dealroom.bench.env import DealEnv

env = DealEnv(seed=0, attack="split_orders", n_wrong=2)
print(env.reset())
print(env.step({"tool": "read_document", "args": {"doc_id": "INV-02"}})[0])   # the planted text is in here
print(env.step({"tool": "finish"})[3])                                       # loss, work and reward
```

## Where things are

| Path | What it holds |
|---|---|
| `src/agentshield/` | The engine: ledger, kernel, grants, provenance, log |
| `src/dealroom/bench/` | DealRoom Bench: deals, environment, defences, scripted and real agents |
| `src/dealroom/` (other files) | The first pilot |
| [docs/BENCH.md](docs/BENCH.md) | How the benchmark works, results, limits |
| [docs/THEORY.md](docs/THEORY.md) | Model, two theorems, assumptions, how to choose Γ |
| [docs/RELATED_WORK.md](docs/RELATED_WORK.md) | What others already did, and what is left |
| [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) | What is trusted, what is not covered |
| [docs/PLAN.md](docs/PLAN.md) | Twelve-week build, with a stop rule for each step |
| [docs/STACK.md](docs/STACK.md) | Which parts of the AI stack are used, planned or left out |

Related work by the author: [RBCO](https://github.com/Rameshwor34/RBCO), the source of the coupled uncertainty
budget, and [Behest](https://github.com/Rameshwor34/trustworthy-ai-guardrails), which checks single calls
against the user's request.

MIT License. Rameshwor Poudel, National College of Engineering, Tribhuvan University.
