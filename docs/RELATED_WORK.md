# Related work, and what is left

Searched on 24 December 2026 through arXiv metadata and full text where marked. This is not a systematic review.

| Work | What it already does | What it leaves open or does differently |
|---|---|---|
| [Irreversibility Budget](https://arxiv.org/abs/2609.00275), SOSP 2026 workshop (key sections read) | Shared ledger over agents, workflows and tenants. Prices effects at a loss quantile, outside the agent | Guarantee covers declared charges only. Names conservative, dependency-aware pricing as the open problem |
| [Progressive Risk Vesting](https://arxiv.org/abs/2609.01035) (key sections read) | Harm bound for trees of agents that spawn others | Needs a valid certificate for each activation, given the whole history |
| [G-CARB](https://arxiv.org/abs/2610.05563) (key sections read) | Conformal limit on expected ledger loss before stopping | Bound is an average and needs exchangeable episodes, which an adaptive attacker breaks |
| [Role-stratified conformal control](https://arxiv.org/abs/2607.24343) (abstract) | Separate risk budgets for each kind of argument | Works per tool call |
| [Learned safety games](https://arxiv.org/abs/2612.23339) (key sections read) | Blocks calls by adversarial search over an abstract state | Evaluated on AgentDojo; reports that long-horizon safety with progress is still open |
| [Robust reachability shields](https://arxiv.org/abs/2610.16865) (abstract) | Certifies the probability of reaching an unsafe state, for any controller | Closest in spirit. **Must be read in full before any novelty claim** |
| [APPA](https://arxiv.org/abs/2607.24625) (abstract) | Information-flow control that can recover from taint | Tracks flows, not amounts. Could be combined with a ledger |
| [STAC](https://arxiv.org/abs/2509.25624) (abstract) | Attacks built from harmless-looking tool chains | An attack source for our evaluation |
| [DeputyBench, SudoBench, FinVault](https://arxiv.org/abs/2601.07853), [PARSE](https://arxiv.org/abs/2606.17467) (abstracts) | Authorization, finance safety, and injections in real professional documents | None of the abstracts mentions loss that builds up while prices are wrong |

## The claim we want to test

> A ledger can keep an adversarial agent's **real** cumulative loss inside a budget when a bounded number of dependency
> classes are mispriced, and it completes more honest work than a plain ledger tuned to be equally safe.

The parts are known: budgeted uncertainty sets, risk ledgers, capability systems. The possible contribution is their
combination as an online rule, a way to estimate deviations and classes from data, and a benchmark that measures loss and
honest work together. If a closer paper turns up, this page changes first.
