# How decisions travel

## The architect has a continuing job

At inception the human defines a vision, a measurable user outcome and boundaries.
The architect translates those into a small work order with a falsifiable
assumption, another option, a reason to pause and acceptance checks. A reviewer
later judges the work independently. The architect then returns to the original
user outcome with the new information. These roles use different credentials.

| Point in the build | Question | Durable evidence |
|---|---|---|
| Proposal | Which assumption would change our choice? | Scope, alternative, stop condition, test and cap |
| During work | What have we learned that changes the odds? | Checkpoint, observation, research or risk |
| Verification | What actually ran and on which bytes? | Missing and forbidden strings, pass flag and SHA-256 |
| Review | How could the test be misleading? | Independent challenge, citation, verdict and recommendation |
| Reflection | Should we continue, change course or stop? | Options, expected impact and architect recommendation |
| Owner decision | What exactly may happen now? | Reference, rationale, actor, time, revision and outcome |

Every submitted research finding during an open order, reported risk, failed
verification and review forces reflection. A new signal invalidates even an
assessment awaiting an owner vote. On a pivot the owner closes the old scope.
The architect can propose a new charter or a narrower experiment. Adopting a
charter and authorizing execution are separate votes. Closing an order never
authorizes another. An owner may stop at any time. For a disputed recommendation,
record the objection and request another assessment via signal, or stop the order.

For longer projects, split work at consequential decisions. At every checkpoint
ask whether the assumed user, goal, constraints or cost changed. Call signal
immediately if they did. In the absence of observations no software can infer
that the plan has become wrong. A heartbeat only proves a recorded event.

## One authoritative record

Project files live under .relay/. Start with AGENTS.md and STATE.md. Read LATEST.md
for the working checkpoint and INBOX.md for the current assignment or review.
The packet command derives fresh context from tracker.json. It includes two
recent outcomes and findings, active risks and the current artifact. Older
details stay in events. Look up a revision there for a disputed assertion,
correction or earlier artifact. Never erase a prior decision to correct it.

tracker.json holds the charter, role roster, policy, current state and chronological
events including the data supplied for each action. A new proposal preserves old
evidence in events and results. UTC event times are Unix seconds. Revisions give
the definitive sequence. Each event captures the phase and next gate. The
checkpoint adds the exact next task, draft, unknowns and precautions. activity.jsonl
and all Markdown views can be regenerated. Use refresh after a crash. Views may
lag a committed record. The inbox snapshot changes with every recorded write.
No live chat, remote issue, Git branch or model memory can overwrite the record.

## Failover drill

1. Stop external work. Identify the single authoritative controller and confirm
   the current revision, last evidence, ticket, outstanding charge and owner decision.
   If two independent copies may be live, freeze both and reconcile manually.
2. For a planned transfer, checkpoint and release. If the lead disappears, the
   owner can assign an enrolled alternate immediately. This revokes the old lease.
   An expired lead may reclaim with its current credential if still assigned.
3. Claim and read the new epoch. Record a resume checkpoint before further lead
   work. Preserve the open ticket and draft. An assigned replacement builder can
   submit that same ticket. Never reissue it. If the work is lost, confirm no
   effects remain and have the owner reconcile the ticket before a fresh dispatch.
   Charges remain reserved. A stopped order retires its ticket.
4. Cross-check the artifact hash, open concerns and exact next step. Resume only
   the authorized scope. Refresh stale views. If evidence or a key is missing,
   stop and recover it from a separate secure backup.

A local directory lock serializes read, check and atomic replacement. Each
mutation needs the current revision. Lead operations additionally check lease
expiry and epoch. The lease is renewed by a lead beat, checkpoint or resume.
Use a reliable host clock. Keep a single writer machine on a local filesystem.
Never point two controllers at independently cloned or synchronized copies.

For disaster recovery stop the old controller, restore the latest trusted
tracker and matching key vault separately, confirm the revision against your
last independent backup record, and rebuild views. A stale backup cannot prove
that no later effects occurred. The test suite restores only the record into
a clean directory and the demo starts a worker with no conversation.

## Enforced boundaries

| Controller enforces | Operator or agent must ensure |
|---|---|
| Distinct actor credentials, roles and order participation checks | Different people or independent sessions, key custody, truthful authorship |
| Frozen paths, checks, revision, phases and ticket uniqueness | External processes stay inside their own OS sandbox |
| One logical text artifact per order, held as data | Check that claimed evidence is relevant and complete |
| Units reserved before dispatch, order and project caps | Choose units, meter actual provider charges and halt external jobs |
| Required review and reflection, rejection of stale replies | Report surprises promptly, challenge assumptions sincerely |
| Managed issue target, owner key and current preview digest | Protect Git access, inspect content and authorize each external release |

Use a trusted operator account for the controller. Give workers only a reviewed
packet and import their replies. Someone with direct write access to the tracker
or access to all the keys can bypass these rules. This is neither a distributed
lock service nor an immutable audit log. The framework prevents duplicate accepted
submissions, but cannot revoke an already running external process or guarantee
exactly-once effects outside the controller. No automatic billing or command execution.
