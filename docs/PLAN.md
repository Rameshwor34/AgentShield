# Twelve-week plan

Two rules. Every step ends in something that runs and a number in a table. Every step has a stop rule, so a bad idea costs
one week and not three. Hardware: one laptop with an RTX 5060 (8 GB), plus free or rented GPUs only where noted.

**Question for the whole project:** when a firm's own records are partly wrong, how can a defence keep real loss inside a
limit and still leave budget for the work that was asked for?

| Week | Build | Done when | Stop or change if |
|---|---|---|---|
| 0 (done) | Kernel, robust ledger, first pilot, DealRoom Bench 0.1, runner for real models | Tests pass, tables regenerate | |
| 1 | Local models through Ollama on DealRoom Bench. Try separate budgets for work backed by independent evidence | A table for 2 models over 5 deals; honest work under attack above 90% at the same limit | The models fail most tasks without attacks: use a stronger one. Evidence can be forged as easily as the call: drop the idea and report it |
| 2 | Adapters for AgentDojo and STAC; Behest as an optional per-call check | Same table on tasks written by others | A budget cannot be stated for their tasks: say so, use STAC only |
| 3 | Read the five nearest papers in full; reimplement the nominal ledger and a conformal gate as baselines | Baselines reproduce one published trend | A paper already does this: move the claim to estimation or to the benchmark |
| 4 | MCP gateway and FastAPI control plane; Postgres ledger with atomic reservations | Two processes cannot overdraw, under load and after a crash | |
| 5 | Learn deviations: LightGBM quantiles with conformal calibration | Coverage on held-out and on shifted data | Coverage breaks under shift: widen with a worst-case factor and report the cost |
| 6 | Learn classes: rules, then graph clustering, then a small GNN | Beats the rules on held-out shared causes | The GNN does not beat clustering: drop it and report that |
| 7 | Injection scorer: SFT with QLoRA on a small model, compared with DPO | It may **raise** a deviation and never lower one | No gain in honest work at equal loss: leave it out |
| 8 | Serve it: GGUF against AWQ, vLLM, prefix cache; trace with OpenTelemetry | Latency, cost and accuracy in one table | |
| 9 | Injections in scans and charts: OCR against a vision model | Table by carrier: text, scan, chart | |
| 10 | Adaptive red team: search and an LLM attacker against the frozen version | Every success is published with its cause | |
| 11 | Ablations, sensitivity to Γ, r and class errors; pre-registered final run | One command reproduces every table | |
| 12 | Paper draft, version 1.0, five-minute demo | A person outside the project installs it unaided | |

## Two tracks, kept apart

| | AgentShield (this repository) | DealRoom Bench (a later, separate repository) |
|---|---|---|
| What | The enforcement engine | A benchmark of long finance tasks that scores loss and honest work together |
| Seeds here | `src/agentshield` | `src/dealroom` is a development version |
| Link | Installed as a package, as one baseline among several | Must run without AgentShield |

The benchmark must not depend on the engine: a benchmark that needs its author's defence is a weak benchmark.

## Product path

The likely buyer runs agents that can pay, send or change something. The product is the gateway (week 4) with budgets, a log
and a report of worst-case exposure. Before building more than that, ask ten such teams one question: *what is the most
your agent could lose you in a day, and how do you know?* If nobody worries about the answer, the product idea is wrong,
even if the paper is right.
