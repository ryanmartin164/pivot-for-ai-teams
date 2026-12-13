# Verifying work outside the controller

A passing text check proves that a word appeared. To require a real test,
put `"checks": ["smoke"]` in the proposed work order and define the exact
test, target and expected result in its acceptance criteria before authorization.
Use 1–64 unique IDs, each beginning with a lowercase letter and containing
up to 48 lowercase letters, digits or hyphens. Only a pass on every frozen
check satisfies the external requirement.

For code, pin the source revision in the order's `commit` field and submit a
text manifest with that full Git SHA as a separate word and the deliverable's
digest. Verify the source and bytes independently before
testing. The controller binds the receipt to the submitted **manifest text**
and the current material snapshot. It cannot see whether an external runner
actually used that checkout. Do not substitute a mutable branch name.

## Prepare a receipt

The reviewer starts with the packet at `awaiting_attestation`. Run the approved
test in an isolated workspace with trusted tooling. Keep the complete logs
in a private evidence store. Run these commands from the release folder,
with `project` and `vault` set as in the README. Use a fresh, private directory
for the packet and results.

The following example is for the synthetic workshop order with an added
`smoke` check that the notice starts with the event name. The sample test reads
the draft as data. It never runs the submitted artifact.

~~~sh
work=$(mktemp -d)
python3 relay.py "$project" packet > "$work/packet.json"
python3 - "$work/packet.json" > "$work/smoke.log" 2>&1 <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as stream:
    artifact = json.load(stream)["artifact"]
print(artifact["ticket"], artifact["sha256"])
passed = artifact["text"].startswith("Workshop ")
print("Event name first", passed)
sys.exit(0 if passed else 1)
PY
code=$?
python3 evidence.py "$work/packet.json" --run review-1 \
  --result smoke "$code" 1 "python3 - packet.json (event name first)" "$work/smoke.log" \
  > "$work/report.json"
python3 evidence.py "$work/packet.json" --verify "$work/report.json" \
  --log smoke "$work/smoke.log"
~~~

`--result` takes the check ID, integer exit code, number of checks actually
run, a single-line command description and a nonempty log file. Repeat it for
each check. Keep secrets and private paths out of descriptions. A zero exit
with zero tests cannot count as a pass. Record missing tests with
`--unverified smoke "No test runner available"` or a nonapplicable check with
`--inapplicable smoke "Feature removed"` instead of a result. Both block
acceptance and require reconsideration. A nonzero exit is a failure.
Generating a valid report succeeds even for failed checks. The separate
`--verify` command compares the receipt to the packet and log bytes and exits
zero only on a pass.

## Authenticate the finding

Inspect the receipt and logs, including any failing results. The credential
belongs to the operator or verifier, never the implemented work. For a valid
receipt, submit the actual finding, including any failure.

~~~sh
revision=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["revision"])' "$work/packet.json")
python3 relay.py "$project" attest "@$work/report.json" \
  --key "$vault/critic.key" --at "$revision"
~~~

For a strategic order with external checks, the researcher gets a **new**
packet at `awaiting_reproduction`, repeats the checks independently and
submits a fresh report with a distinct run ID using `reproduce` and the
researcher's credential (`scout.key` in the example). Keep the first
packet, receipt and logs intact. For a strategic text-only order **without**
external checks, the researcher instead submits `reproduce` with a single
`evidence` field describing the independent observation. The controller
repeats the frozen text checks. The technical review and architect's assessment
are separate decisions.

Receipts contain the ticket, artifact hash, material snapshot, verifier run
ID and exact check results. Log hashes identify the private evidence.
The controller authenticates the submitting credential, checks the binding
and rejects self-verification. It does not upload logs, validate a remote
runner's identity, certify that a human inspected the output, or execute
command strings. Reviewers must verify the provenance of the logs. A hash
alone cannot establish truth.

## Optional Ariadne input

Append `--ariadne proof/summary.json 17 run_93` to both evidence commands,
using independently confirmed task and run IDs. Seldon compares them to the
summary, records its SHA-256 and CI fields and ignores agent-authored
walkthroughs and links. A failed upstream CI result or positive failure count
blocks a pass even with a green local result. A native pass alone never
suffices. Supply separate test evidence or record an unverified result.

This read-only adapter targets the
[Ariadne proof format](https://github.com/haha-systems/ariadne/blob/c5085585bcd10c81705f9c19addfc186297e949a/internal/domain/run.go)
at c508558. Its [collector](https://github.com/haha-systems/ariadne/blob/c5085585bcd10c81705f9c19addfc186297e949a/internal/proof/collector.go)
can report success without discovering a CI command. Counts can also be
zero for unsupported output formats. No Ariadne installation, execution,
polling, landing or access token is needed. Ariadne is
[Apache-2.0 licensed](https://github.com/haha-systems/ariadne/blob/c5085585bcd10c81705f9c19addfc186297e949a/LICENSE).
This adapter reads JSON and bundles no upstream code.
