# Final3 · Design, acceptance and selection

## Design

The [frozen schedule](schedule.json) allocates 63 positions. Each of TOP-01, TOP-02 and TOP-03 contains seven blocks of three deployments, in that topology order. Within a block the original algorithm sorts the M, S and L aliases by the SHA-256 digest of the UTF-8 string `seed:topology:block:alias` with seed 20270113 and block numbers starting at one. Use the archived block strings and [slot ledger](slots.csv) to distinguish planned order, actual dispatch, retries and final disposition. Each deployment had 21 planned positions. The three topologies offer three, one and two faults per execution, respectively.

The original OpenCode 1.19.3 sessions used a common guarded read-only CML tool surface and the [same template](../prompt-and-scoring/diagnostic-v2.0.md). Only the lab reference was substituted. Mistral ran with qualified defaults. Sol and Luna used tool calling and reasoning effort set to none. Each request had a 120 s response-header limit within a 900 s diagnostic deadline. The header limit did not bound completion of streaming. Ordinary experimental retries were limited to one per slot. Quota deferrals preserved the ordinal. A pre-execution interruption did not use an ordinary ordinal.

## Integrity and acceptance

Only one fixture was active at a time. The controller checked lab identity, node inventory, wiring, readiness, capture state and the approved [baseline fingerprints](../../topologies/verification.csv). TOP-01 included a 120 s stabilization period. A fresh invocation, a retry or a resumed controller required a full preflight. After acceptance, the same controller could reuse the preceding reconciled postflight as a hash-bound preflight with lightweight identity, state, inventory and capture checks. A change between snapshots could escape detection if the lightweight checks did not expose it.

Each attempt used a fresh isolated session. The controller reconciled the submitted prompt, session identity, exported text, stream, tool audit, scope and retained evidence. It required a complete matching postflight and valid fault predicates. Failed tool calls and technical mistakes alone did not disqualify an otherwise complete session. Unresolved integrity or safety issues caused a hold. Diagnostic quality never determined acceptance. The accepted set had 16 full preflights, 44 verified continuous references and 60 passing contemporaneous postflights. The four completion markers remain accepted under the [final-message rule](../prompt-and-scoring/scoring.md).

The final [reliability ledger](../results/reliability.csv) includes 77 dispatches, 71 ordinary executions, eight ordinary retries and five accepted replacements. Six startup validation stops occurred outside dispatch totals, two on TOP-02 and four on TOP-03. Four quota holds account for additional release entries in the journal. Missing duration data limit total recorded diagnosis time.

## HOST-BR investigation and final exclusions

The controller issued specific rulings for D56 and D63. The 20 December integrity amendment allowed an ordinary second attempt after a timeout-only incomplete first postflight when all available fingerprints matched, evidence and safety checks passed, the reconnect was exhausted and a separate recovery activation passed all 12 checks. The replacement required a new session and full checks. The original observation remained incomplete. Recovery could establish readiness only.

| Sol position | Slot | Ordinary dispatches | Final disposition |
|---:|---|---|---|
| 46 | TOP-03-B02-P1 | D68, D73 | Permanently unfilled |
| 49 | TOP-03-B03-P1 | D75, D76 | Permanently unfilled |
| 55 | TOP-03-B05-P1 | D78, D79 | Permanently unfilled |

D74 stopped before model execution. The first two permanent decisions were individual authorizations. The exhaustion amendment governed the remaining eligible Sol positions. Both ordinary attempts failed the postflight gate in each row. Nine fingerprints matched and three HOST-BR readings were missing, covering the address and two default gateways. No third attempt was allowed.

The archived post-campaign investigation found that foreground IPv6 traceroute could continue on the shared console after the 60 s tool request expired. Replaying D73 reproduced the nine matches and three missing readings. The other five replays recovered the prompt after a bounded interrupt. Among 25 completed reports reaching HOST-BR postflight, seven of eight default-duration traces preceded a host failure, compared with zero of 17 limited or absent traces. These related observations support a timing mechanism. They do not establish a general CML outage or determine the direction of selection bias.

The six excluded reports supply no scores. Three unfilled positions remove six opportunities from the planned 126. Matching drops the six accepted Mistral and Luna executions in those incomplete blocks. Both comparisons retain the same four selected Sol TOP-03 executions. The investigation supplied no additional experimental runs.
