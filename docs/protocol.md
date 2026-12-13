# JSON protocol

Use Python 3.12+ on a local POSIX filesystem supporting flock on directories.
The CLI accepts PROJECT ACTION followed by one JSON object or @file. It prints
a JSON packet on successful local changes. A refused transition exits nonzero.
For Python adapters call pivot.run(project, action, data, key=path, at=revision,
epoch=number). Do not call the internal transition function directly.
After any I/O error read packet before retrying. The commit may have succeeded.

## Configure once

Edit a private copy of templates/project.json. Use six unique lowercase actor
IDs and pre-enroll replacement IDs in alternates. Each gets a random key. Keep
the owner's key private. Store the vault in a new directory whose parent exists.
Only fingerprints go in the project. IDs and tickets start with a letter, use
lowercase ASCII letters, digits or hyphens, and are at most 48 characters.
Avoid personal names. Use abstract integer budget units. Set lease_seconds
between 1 and 86400. Use a heartbeat more often than the lease interval.
Paths are logical, simple filenames ending in .txt, .md, .json or .py. No
artifact is executed. Policy changes beyond the charter and role transfers
require a new project. Retain the closed project for history.

The [adaptive example](../templates/adaptive-project.json) allows a one-unit
edit on typo.md and raises orders at four units to strategic. The optional
configuration fields are `lightweight_paths`, `strategic_units` and
`status_repo`. Omit them for standard review and disabled commit publishing.

### Optional proposal fields

- `mode` can be standard (default), lightweight or strategic. Lightweight
  requires an owner-listed .md or .txt file, a limit of one, and no external
  checks. Ineligible requests use at least standard review.
- `risks` is a list. Any of architecture, irreversible, publication, high-cost
  and sensitive-data requires strategic review. A limit at or above
  strategic_units, an escalation or two failed checks or requested revisions
  also requires strategic review. Report real risks even when a field is optional.
- `checks` freezes external check IDs. It is mandatory for Python artifacts,
  a method binding or a pinned commit. See the [strategic example](../templates/strategic-order.json).
- `binding` holds a method, unit and SHA-256 from the [method adapter](methods.md).
  Use it when authorizing work against an existing plan.
- `commit` is a full 40-character lowercase Git SHA for an existing change
  under evaluation. Include it as a separate word in the submission. A later
  commit needs its own order. Verify the checkout and test provenance separately.

## Adapter interface

Use packet without a key to get current context on the trusted host. Keep tracker
files private. Every local mutation requires --key FILE and --at REVISION.
Lead actions after claim require --epoch NUMBER except signal and escalate. Use an empty
object for actions without fields. Templates show complete example payloads.
Template fields are required unless marked optional. Text is UTF-8, up to 64 KiB for
a draft or submission and 2,000 bytes per ordinary field. Use a meaningful
explicit absence such as "No blockers observed" where appropriate.

| Action | Actor | Input and effect |
|---|---|---|
| propose | Architect | work-order.json freezes one plan and positive unit limit |
| reframe | Architect | reframe.json proposes a charter while no order is open |
| decide | Owner | decision.json with unique reference and reason |
| assign | Owner | assignment.json transfers any agent role to an available alternate |
| claim / release | Lead | Empty object acquires a new epoch or yields control |
| beat | Lead | activity.json renews the lease with a recorded observation |
| resume | Lead | resume.json confirms workers, changes and costs under a new lease |
| checkpoint | Lead or current worker | checkpoint.json records the draft and next action |
| dispatch | Lead | dispatch.json reserves units and issues a unique ticket |
| begin | Lead | ticket and binding claim a single start on a bound order |
| submit | Worker | submission.json returns a bounded artifact on that ticket |
| verify | Lead | Empty object runs all required and forbidden substring checks locally |
| attest | Reviewer | [Test receipt](evidence.md) at awaiting_attestation |
| reproduce | Researcher | Fresh receipt at awaiting_reproduction, or an evidence string in an object for text-only checks |
| review | Reviewer | review.json gives pass or revise with evidence and challenge |
| research | Researcher | research.json records a finding and pauses any open order |
| signal | Any current role | risk.json pauses work for the architect |
| escalate | Any current role | reason raises review to strategic and pauses |
| assess | Architect | assessment.json recommends continue, pivot or stop. Use strategic-assessment.json at strategic level |
| reconcile | Owner | ticket and reason retire a lost ticket in working phase |
| publish | Owner | sha256 of exact dashboard preview, only if configured |
| gate | Local reader | order ID in order, sha256 and commit if pinned. Nonzero unless that exact target has current acceptance |
| status-preview | Local reader | Empty object returns the exact configured GitHub status and digest |
| publish-status | Owner | sha256 of status preview, only if configured |

An execution adapter reads order, ticket, checkpoint and constraints from packet.
It returns submit with the same ticket and path. Verification compares exact
case-sensitive substrings with the original text, binds the report to its hash
and stores failed checks too. Read check_status for the combined result.
verification.passed describes only the local text check. Required test receipts
must pass before review. Independently verify the external logs and checkout.
An unverified or inapplicable result needs reflection, a resume decision and
fresh verification. A passing literal check cannot prove program correctness.

For detached agents return an envelope with revision (integer), snapshot (string),
action and data (object). Copy the first two values from the inbox. The operator
imports using reply @answer.json --key FILE. Only propose, reframe, assess,
review, signal, research, escalate, submit, checkpoint, attest and reproduce can
arrive this way. A heartbeat alone keeps a detached reply usable, except for
checkpoints. All other changes require a fresh reply. Local commands always
require the current revision. Never paste a newer snapshot onto an old reply.

## Decision vocabulary

- authorize moves a proposal to ready. stop closes a proposal or any open order.
- adopt and decline resolve a pending charter. Neither authorizes execution.
- resume restores the paused step after a continue recommendation. A failed
  check or revise verdict returns to ready for a fresh ticket within the cap.
- accept closes verified, independently passed work after a continue assessment.
  Lightweight work can go from successful verification to the owner directly.
  Pivot and stop recommendations prevent acceptance. Use a new order for new scope.

A returned "closed" phase can mean stopped or accepted. Read recent_results.
Review, decision and artifact history are retained in the event sequence.
The acceptance field and gate refer only to an acceptance at the current
revision. A later record, including a new research result or assignment,
retires that gate. Historical results remain available.

## Upgrade an existing project to PIVOT

Stop the previous controller and back up the project and vault separately.
Run `python3 pivot.py "$project" packet` and check the revision, active
ticket and last decision. Use `refresh` to rebuild the read-only views.
The command `python3 pivot.py --version` identifies the installed controller.

New projects use `.pivot/`. The 1.0 entry point `relay.py` still works.
PIVOT opens an existing `.relay/` directory in place, preserving the tracker,
lease, checkpoints, message format and duplicate notice markers. Leave that
directory intact. Do not run init again or copy a second live controller.
If both directories exist the controller refuses to choose between them.
Keep both directory names out of version control in your own workspace.

For installed integrations, replace the old skill and host packages with
`pivot-for-ai-teams`. Replace any existing method hooks with the
[PIVOT hooks](methods.md) and use `PIVOT_HOME` and `PIVOT_RUN`.
Do not start an already claimed ticket again. For protected branches,
verify the new [pivot/acceptance status](integrations.md) on a test commit
and require it before removing the old check. Use the new preview digest
when publishing the renamed dashboard.

### Earlier release candidate records

For projects created before 1.0, version 1 records are
read conservatively and stored as version 2 on the next successful transition.
Open orders require fresh reflection and any previously authorized order
also needs lead recovery. Stop legacy Python orders and propose new checks.
Old accepted records retain their history and cannot grant a new release gate.
Use the new release's templates for resume and strategic assessments.
