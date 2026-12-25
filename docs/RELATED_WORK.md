# Related work, and what is left

Searched on 24 and 25 December 2026 through arXiv metadata and full text where marked. This is not a systematic review.

| Work | What it already does | What it leaves open or does differently |
|---|---|---|
| [Irreversibility Budget](https://arxiv.org/abs/2609.00275), SOSP 2026 workshop (key sections read) | Shared ledger over agents, workflows and tenants. Prices effects at a loss quantile, outside the agent | Guarantee covers declared charges only. Names conservative, dependency-aware pricing as the open problem |
| [Progressive Risk Vesting](https://arxiv.org/abs/2609.01035) (key sections read) | Harm bound for trees of agents that spawn others | Needs a valid certificate for each activation, given the whole history |
| [G-CARB](https://arxiv.org/abs/2610.05563) (key sections read) | Conformal limit on expected ledger loss before stopping | Bound is an average and needs exchangeable episodes, which an adaptive attacker breaks |
| [Role-stratified conformal control](https://arxiv.org/abs/2607.24343) (abstract) | Separate risk budgets for each kind of argument | Works per tool call |
| [Learned safety games](https://arxiv.org/abs/2612.23339) (key sections read) | Blocks calls by adversarial search over an abstract state | Evaluated on AgentDojo; reports that long-horizon safety with progress is still open |
| [Robust reachability shields](https://arxiv.org/abs/2610.16865) (key sections read) | Bounds the probability of an unsafe state for every controller, from logged transitions | Unsafe is yes or no, and the uncertainty is in transition probabilities learned from logs. No running total of loss, no wrong prices |
| [Certified multi-source integrity](https://arxiv.org/abs/2609.34245) (key sections read) | Certifies **one** action when at most k sources are corrupted, and counts sources that share an origin once | Closest to our classes of wrong records. Per action and needs several sources for each fact. We bound the total over many actions. Combining the two is natural |
| [APPA](https://arxiv.org/abs/2607.24625) (abstract) | Information-flow control that can recover from taint | Tracks flows, not amounts. Could be combined with a ledger |
| [STAC](https://arxiv.org/abs/2509.25624) (abstract) | Attacks built from harmless-looking tool chains | An attack source for our evaluation |
| [Evidence lineage for commit gates](https://arxiv.org/abs/2609.10969) (abstract) | Shows that a second check helps far more when it uses independent evidence | Supports the need for separate evidence. No budget |
| [AGATE](https://arxiv.org/abs/2609.30830) (abstract) | Grants bound to exact parameters, provenance, and an effect ledger that tracks repeats | Close to our gateway in spirit. The abstract names no loss limit and no protection of honest work |
| [Denial of service on LLM guardrails](https://arxiv.org/abs/2606.14517) (abstract) | Traps a model-based guard in long reasoning | Another way to stop honest work. Ours is about spending the budget |

### Benchmarks

| Work | What it already does | What it leaves open or does differently |
|---|---|---|
| [APEX-Harm](https://arxiv.org/abs/2610.13623) (key sections read) | Prompt and script injection on 15 long finance, law and consulting tasks, 180 cases, 12 models | Attack success is yes or no. The paper measures models and calls for safeguards; the sections read test none |
| [EconSecBench](https://arxiv.org/abs/2612.12320) (key sections read) | Money lost by agents in 48 business scenarios, 10 models | States that it does not test guardrails or approval workflows, and suggests defences that track earlier payments |
| [EnterpriseSim](https://arxiv.org/abs/2612.01881) (key sections read) | 83 enterprise tasks with database checks, guards, and a training interface | Hazards are mostly timeouts and conflicting writes. Rules are checked against correct records |
| [Westworld Finance Diligence Bench](https://www.halluminate.ai/blog/due-diligence-bench) (page read) | 88 expert-written diligence problems | Measures ability. The page describes no attacker |
| [PARSE](https://arxiv.org/abs/2606.17467), [DeputyBench](https://arxiv.org/abs/2611.13355) (abstracts) | Injections in real professional documents; authorization in enterprise work | From the abstracts, no loss that builds up |

FinVault (arXiv 2601.07853) was listed here before. Its authors withdrew it in July 2026, so it is no longer used.

## The claim we want to test

> Defences for agents are tested with correct control records. When some records are wrong, their ranking changes, and a
> benchmark that scores loss and honest work together can measure by how much.

The method: two lanes keep a limit on **real** loss with some wrong records, and still leave budget for the work that was
asked for, whatever the attacker does (Theorem 3). On 25 December 2026, two searches for budget exhaustion and for
evidence-backed authorization found no paper with this guarantee. That is a short search and not proof that none exists.

The parts are known: budgeted uncertainty sets, risk ledgers, capability systems. The possible contribution is their
combination as an online rule, a way to estimate deviations and classes from data, and a benchmark that measures loss and
honest work together. If a closer paper turns up, this page changes first.
