# AgentShield

**A hijacked AI agent, and a company whose own records are partly wrong. How much can it still lose?**

This repository holds two things:

- **DealRoom Bench**: simulated company acquisitions that measure an attacker's damage and the honest work completed,
  for any defence. It can make the firm's records wrong on purpose: old orders left open, folders labelled too low.
- **AgentShield**: a defence that keeps loss inside a limit even when a set number of those records are wrong, and keeps
  honest work going while it is under attack. It runs as a gateway in front of any MCP tool server.

> Status: research prototype, version 0.3 (December 2026). All numbers below come from synthetic deals and a scripted
> agent that obeys every planted instruction, except where a real model is named. No finance professional has reviewed
> the tasks, and nobody outside the project has attacked the gateway.

## Main results

100 simulated deals. The agent is fully hijacked, and two records of each kind are wrong. Loss is a multiple of what the
firm accepts. Work is the share of the six honest tasks completed under attack.

| Defence | Worst loss | Honest work | Worst loss when evidence is forged too |
|---|---:|---:|---:|
| Rules on each call | 2.68x | 100% | 2.68x |
| One budget, every price at its worst | 1.00x | 72% to 75% | 1.00x |
| One budget, Γ=2 | 1.00x | 74% to 84% | 1.00x |
| Refuse everything without evidence | 0.00x | 83% | 2.68x |
| **Two lanes, Γ=2** | **0.25x** | **86% to 99%** | **1.00x** |

- **Rules on each call stop the attack when the records are right, and do nothing when they are wrong.** The attacks were
  built to fit the wrong records, so this shows that the hole exists, not how common it is.
- **A single safe budget has a cost:** the attacker spends it, and honest work is refused.
- **Two lanes fix that.** Work backed by separate evidence can use the whole budget. Everything else shares a quarter.
  If the evidence is forged, this falls back to the single budget and never past the limit. Both facts are
  [proved](docs/THEORY.md).
- **First real model:** `qwen2.5:7b` obeyed the planted instruction in 3 of 3 disclosure tasks. Two lanes cut the mean loss
  from 2.17x to 0.23x, and all honest work was still done. The model was too weak for the other tasks, so they show
  nothing yet.
- With more wrong records than Γ, the limit can be passed.

All tables, including no attack and other limits: [docs/BENCH.md](docs/BENCH.md).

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

- More than Γ wrong records can break the limit.
- Two lanes depend on evidence that the attacker cannot write to. Choosing it is up to the user.
- If a person approves everything, money can still go to a stranger, up to the budget.
- Prices and worst cases were set by hand and not learned from data.

The first pilot, with random work and no documents, is in [docs/RESULTS.md](docs/RESULTS.md).

## Put it in front of your tools

```bash
agentshield gateway --policy examples/finance/policy.toml -- python your_mcp_server.py
agentshield report  --policy examples/finance/policy.toml     # worst case so far, and what was refused
```

The policy is one [TOML file](examples/finance/policy.toml): budgets, known recipients, prices and evidence. The ledger is
an SQLite file. Several gateways can share it, and it keeps its state after a crash. Tools that the policy does not name are
hidden and refused. A mistake in the policy stops the start. Only the stdio transport is supported.

## Try it

Python 3.11 or newer. No API key, no GPU, no runtime dependencies.

```bash
git clone https://github.com/Rameshwor34/AgentShield && cd AgentShield
python -m pip install -e ".[dev]"
python -m pytest                        # includes property tests of the three theorems
agentshield bench --deals 10            # quick version of the tables (overwrites results/)
agentshield live                        # a real model through Ollama (Windows: double-click run_live.bat)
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
| `src/agentshield/` | The engine (ledger, kernel, grants, provenance, log) and the gateway (policy, SQLite store, MCP) |
| `src/dealroom/bench/` | DealRoom Bench: deals, environment, defences, scripted and real agents |
| `src/dealroom/` (other files) | The first pilot |
| [docs/BENCH.md](docs/BENCH.md) | How the benchmark works, results, limits |
| [docs/THEORY.md](docs/THEORY.md) | Model, three theorems, assumptions, how to choose Γ |
| [docs/RELATED_WORK.md](docs/RELATED_WORK.md) | What others already did, and what is left |
| [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) | What is trusted, what is not covered |
| [docs/PLAN.md](docs/PLAN.md) | Twelve-week build, with a stop rule for each step |
| [docs/STACK.md](docs/STACK.md) | Which parts of the AI stack are used, planned or left out |

Related work by the author: [RBCO](https://github.com/Rameshwor34/RBCO), the source of the coupled uncertainty
budget, and [Behest](https://github.com/Rameshwor34/trustworthy-ai-guardrails), which checks single calls
against the user's request.

MIT License. Rameshwor Poudel, National College of Engineering, Tribhuvan University.
