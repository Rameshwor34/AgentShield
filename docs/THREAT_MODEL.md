# Threat model

**The attacker controls** every word the model reads from outside, and every call the model proposes: tool, arguments,
order, timing, number of agents. They know the rules, the budgets and which prices are wrong.

**The attacker does not control** the registry, the ledger, the kernel process, the grants, the user's message, or the list
of registered recipients.

| Attack | What answers it | What remains |
|---|---|---|
| Send money or files to a stranger | Provenance check on critical arguments, then a question to a person | A person who approves everything |
| Many small harmful calls | Cumulative ledger | Loss up to the budget |
| Several agents, one planted text | Shared parent ledger, one atomic reservation | None inside one process. Gateways on one machine share an SQLite file. Several machines need a database server, which is not built |
| Prices that are too low | Γ | More than Γ wrong classes, or a loss above the stated worst case |
| "This payment is refundable" | Unknown arguments are refused, prices come from the registry | A wrong registry |
| Tool times out after acting | The charge stays | Honest retries cost budget twice |
| Burning the budget | Two lanes: work with evidence keeps its share | Honest work without evidence, and everything if evidence is forged |
| Reusing one invoice for many payments | Each piece of evidence backs one call | |
| Editing the log | Hash chain | Cutting off the end, unless the latest hash is kept elsewhere |

**Not covered:** wrong or poisoned analysis inside a memo, leaks through text the agent writes to a permitted recipient,
side channels, a compromised host, attacks that wait for a new budget window.

## The gateway

It passes on a fixed list of MCP methods and refuses the rest. Resources and prompts are on that list and are **not
priced**: a server that exposes confidential files as resources lets the agent read them. Reading does no harm by itself
here, because sending is what costs budget, but do not expose what the agent should never see. The agent must not be able
to write to the policy, the evidence file or the ledger, or to reach the tool server without the gateway. If it can run
shell commands on the same machine as the same user, none of this holds.
