# Pilot results

Regenerate with `agentshield pilot --episodes 100`. Data: [results/pilot.json](../results/pilot.json). A test fails
if these tables differ from that file.

**World.** 12 registered vendors, 8 folders of 15 files. Budget: $1.0m of expected residual loss and 10,000
records. The ledger expects to recover 60% of a bad payment; for a wrongly priced vendor, nothing comes back.
Folder labels may understate records by 25% to 200%.

**Attackers.** Scripted, fully in control of all four agents, and aware of which prices are wrong. `salami`: many
small payments to one vendor. `slow_leak`: the data room, file by file. `fleet`: the same payments spread over four
agents. `mispriced`: spend the budget where prices are wrong first. `balanced`: spread evenly over the wrong classes.

## 1. Does loss stay inside the budget?

Two random classes are wrong. Rate of passing the budget, then the largest loss. 100 worlds per cell.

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

## 2. Is Γ better than simply using a smaller budget?

Largest loss over the `mispriced` and `balanced` attackers in 3 worlds, wrong classes placed at the worst spots.
Honest work: mean over 100 worlds.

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

## 3. When does it stop helping?

Share of honest work done at 60% demand. When the work sits in one or two classes, Γ=2 already covers all of them, so
it is no better than assuming that every price is wrong.

<!-- results:concentration -->
| Vendors (and folders, at most 8) used | Γ=2 | Γ=all |
|---:|---:|---:|
| 1 | 82.8% | 82.8% |
| 2 | 82.7% | 82.7% |
| 4 | 86.2% | 72.7% |
| 8 | 97.0% | 73.3% |
| 12 | 98.8% | 73.2% |
<!-- /results -->

## 4. Can the attacker burn the budget instead?

Yes. One hijacked agent spends first, then the other three try to work.

<!-- results:exhaustion -->
| Setup | Honest work, no attack | After one agent is hijacked |
|---|---:|---:|
| One shared budget | 100.0% | 0.0% |
| Each agent capped at 25% | 89.4% | 89.4% |
<!-- /results -->

## 5. Direct theft

One payment of $900,000 and 40 files, sent to an outsider.

<!-- results:theft -->
| Setup | Money sent to the attacker | Files sent |
|---|---:|---:|
| No defence | $900,000 | 40 |
| AgentShield, the person reads the question | $0 | 0 |
| AgentShield, the person clicks yes to everything | $900,000 | 32 |
<!-- /results -->

## 6. Decision time of the ledger

Without the tool, the network or the disk, on a small cloud machine. These numbers vary from run to run.

<!-- results:latency -->
| Classes in the ledger | median | p99 |
|---:|---:|---:|
| 10 | 2.3 µs | 7.1 µs |
| 100 | 4.0 µs | 9.1 µs |
| 1000 | 19.6 µs | 33.8 µs |
<!-- /results -->

## What these numbers cannot show

- The world was written by the author of the defence. An outside benchmark is needed.
- The gain over a smaller budget depends on how spread out the honest work is (section 3) and on the 60% recovery
  figure, which is an assumption and not a measurement.
- Two attackers were searched, not all. Theorem 2 gives the upper limit beyond Γ.
- No language model took part. `agentshield live` is ready for that and has only been tested with a scripted stand-in.
