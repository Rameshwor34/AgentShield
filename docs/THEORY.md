# Theory

## Model

An agent proposes effects i = 1, 2, ... in any order it likes. Each effect i has, for one loss dimension:

- a price `c_i >= 0`, a deviation `d_i >= 0`, and a dependency class `k(i)`, all set outside the agent;
- a real loss `L_i`, unknown when the decision is made.

**Uncertainty set.** There is a set `U` of wrong classes. If `k(i)` is in `U` then `L_i <= c_i + d_i`. If not,
`L_i <= c_i`. The ledger knows neither `U` nor `L_i`.

For a set `S` of admitted effects, let `D_k(S)` be the sum of `d_i` over effects of class `k` in `S`, and

```
W(S) = sum_{i in S} c_i + (sum of the Γ largest D_k(S))
```

The ledger admits `i` only if `W(S + i) <= B`.

## Theorem 1: containment

If `|U| <= Γ`, the real loss of the admitted effects is at most `B` at every moment, for every agent, including one that
knows `U`, picks effects adaptively and runs in many threads.

*Proof.* The admission rule keeps `W(S) <= B` after every step, whatever was proposed, and check-and-reserve is atomic.
For the current `S`, real loss is at most `sum c_i + sum_{k in U} D_k(S)`. Since `|U| <= Γ` and every `D_k >= 0`, the last
sum is at most the sum of the Γ largest `D_k(S)`. So real loss is at most `W(S) <= B`. ∎

`W(S)` can be computed directly because the worst choice of Γ classes is simply the Γ largest totals. This is the grouped
version of the budgeted uncertainty set of Bertsimas and Sim (*The Price of Robustness*, 2004). The step taken here is
its use as an online admission rule for agent effects, with classes standing for shared causes of mispricing.

## Theorem 2: beyond Γ

If `|U| = m > Γ`, real loss is at most `B` plus the sum of `D_k(S)` over the wrong classes, leaving out the Γ largest
of them.

*Proof.* Sort the wrong classes by `D_k`. The first Γ add up to at most the top-Γ sum inside `W(S)`. The rest are the
stated excess. ∎

So the guarantee weakens step by step and does not collapse. If every payment is priced at a share `r` of its amount,
an attacker who spreads evenly over `m` wrong classes reaches

```
loss / B = m / (r·m + (1 - r)·Γ)
```

With `r = 0.4`, `Γ = 2` and `m = 3` that is 1.25. The `balanced` attacker in the pilot finds this value.

## Choosing Γ

If each of `K` available classes is wrong independently with probability at most `q`, Theorem 1 fails to apply with
probability at most `P(Binomial(K, q) > Γ)`. `K` must count every class the agent could reach, not only those it used,
because the attacker chooses where to go. If one cause can break several classes at once, independence is false and those
classes must be merged into one.

## Splitting

Prices are rounded up and add over effects, and `d_i` adds inside a class. So cutting a payment into pieces never lowers
its price or its worst case. A test checks this.

## What is assumed

1. `c_i + d_i` really is an upper limit. If a loss can be larger, the theorem says nothing.
2. The classes are drawn correctly. Two classes with one hidden cause count as two wrong classes, not one.
3. Every effect passes through the kernel. A side channel is not priced.
4. The budget covers one window. An attacker who can wait through `n` windows can cause `n·B`.

Assumptions 1 and 2 are the research problem. Everything else in this file is easy.

## Theorem 3: two lanes keep honest work alive

An attacker who cannot steal past the budget can still burn it, so that honest work is refused. Split calls into two
kinds. A call is *backed* if a separate source asks for exactly that effect, for example an invoice with the same order,
account and amount. Backed calls pay from the whole budget `B`. All others are *open*: they pay from the same budget, and
together may use at most `C <= B`.

Let `H` be the backed work that the firm wants done. **If the attacker's calls are all open and `W(H) <= B - C`, then
every call in `H` is admitted, in any order and whatever the attacker does. The attacker's real loss is at most `C` if
`|U| <= Γ`.**

*Proof.* `W` is subadditive: the prices add, and the Γ largest totals of a sum are at most the sum of the Γ largest
totals of its parts. At any moment the admitted effects are some `H' ⊆ H` and open effects `A` with `W(A) <= C`. For the
next `h` in `H`, `W(H' + h + A) <= W(H) + W(A) <= (B - C) + C = B`, so `h` is admitted. The loss bound is Theorem 1 with
budget `C`, applied to `A`. ∎

**When evidence can be forged,** a forged call counts as backed. The attacker then has the whole of `B`, and the guarantee
is Theorem 1 again: loss at most `B`, and honest work may starve. So false evidence costs the extra protection and never
the limit. This is the difference from a rule that simply demands evidence, which loses everything once evidence is forged.

What makes evidence separate is not solved here. The attacker must not be able to write to its source.

## What a single budget cannot do

If a hijacked agent can make calls that look the same as honest ones, then any rule that stops at a total can be driven to
that total. Honest work after that point is refused. Budgets turn theft into denial of service. Caps per agent limit
how far that spreads.
