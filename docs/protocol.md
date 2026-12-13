# JSON protocol

Use Python 3.12+ on a local POSIX filesystem supporting flock on directories.
The CLI accepts PROJECT ACTION followed by one JSON object or @file. It prints
a JSON packet on successful local changes. A refused transition exits nonzero.
For Python adapters call relay.run(project, action, data, key=path, at=revision,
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
require a new project in this candidate. Retain the closed project for history.

## Adapter interface

Use packet without a key to get current context on the trusted host. Keep tracker
files private. Every local mutation requires --key FILE and --at REVISION.
Lead actions after claim require --epoch NUMBER except signal. Use an empty
object for actions without fields. Templates show complete example payloads.
All fields are required, extra fields rejected. Text is UTF-8, up to 64 KiB for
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
| resume | Lead | checkpoint.json confirms recovery under a new lease |
| checkpoint | Lead or current worker | checkpoint.json records the draft and next action |
| dispatch | Lead | dispatch.json reserves units and issues a unique ticket |
| submit | Worker | submission.json returns a bounded artifact on that ticket |
| verify | Lead | Empty object runs all required and forbidden substring checks locally |
| review | Reviewer | review.json gives pass or revise with evidence and challenge |
| research | Researcher | research.json records a finding and pauses any open order |
| signal | Any current role | risk.json pauses work for the architect |
| assess | Architect | assessment.json recommends continue, pivot or stop |
| reconcile | Owner | ticket and reason retire a lost ticket in working phase |
| publish | Owner | sha256 of exact dashboard preview, only if configured |

An execution adapter reads order, ticket, checkpoint and constraints from packet.
It returns submit with the same ticket and path. Verification compares exact
case-sensitive substrings with the original text, binds the report to its hash
and stores failed checks too. For external tests keep the report in a trusted
evidence store and cite the exact version in the review. External claims are
advisory. A passing literal check proves neither semantics nor program correctness.

For detached agents return an envelope with revision (integer), snapshot (string),
action and data (object). Copy the first two values from the inbox. The operator
imports using reply @answer.json --key FILE. Only propose, reframe, assess,
review, signal, research, submit and checkpoint can arrive this way. Reload
the inbox if any event intervened. Never paste a newer snapshot onto an old reply.

## Decision vocabulary

- authorize moves a proposal to ready. stop closes a proposal or any open order.
- adopt and decline resolve a pending charter. Neither authorizes execution.
- resume restores the paused step after a continue recommendation. A failed
  check or revise verdict returns to ready for a fresh ticket within the cap.
- accept closes verified, independently passed work after a continue assessment.
  Pivot and stop recommendations prevent acceptance. Use a new order for new scope.

A returned "closed" phase can mean stopped or accepted. Read recent_results.
Review, decision and artifact history are retained in the event sequence.
