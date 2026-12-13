# PIVOT for AI Teams 1.1.0

**Protecting Intent and Vision Over Time**

An architect stays responsible for the user outcome through planning,
implementation, review and recovery. Any participant can raise a concern.
The owner decides whether to accept the evidence, change course or stop.

## What's included

- A local controller with adaptive review, fenced lead transfers, late work
  recovery and owner decisions tied to a specific revision.
- A portable Agent Skill, five optional host packages, project templates,
  two offline examples and an automated validation suite.
- Optional Spec Kit and BMad gates, Agent Relay notices, Ariadne proof input,
  independent verification receipts, GitHub Mission Control and commit status.
- [Upgrade guidance](protocol.md) for prior local projects.

## Build and audit

Start with a clean Git checkout with full history. The resulting ZIP runs without Git.
The build never pushes, tags or contacts GitHub.

~~~sh
python3 -B -m unittest discover -s tests -v
python3 -B examples/demo.py
python3 -B examples/strategic.py
python3 -B tools/release.py
(cd dist && shasum -a 256 -c pivot-for-ai-teams-1.1.0.zip.sha256)
~~~

On Linux, use sha256sum in place of shasum -a 256. Compare the digest against
an independently obtained trusted value when authenticity matters. A checksum
stored beside an archive detects corruption but cannot establish authorship.

The release tool checks the exact tracked file inventory, walks reachable
commits, scans past and present contents, rejects unlisted files, symlinks,
binary data, large files, unexpected URLs and common personal data or credential
patterns, checks Python imports and compares every ZIP member with Git.
Only the three individually reviewed commits preceding the rename may
use their retired filenames. The audit still scans their full contents.
Review contributor identities, history, changes, links, generated output and
dependencies manually as well. Automated scans cannot identify every secret.
Never ship project records, raw logs, private templates, vaults or an entire
build directory. Only the named archive and checksum are release assets.

## License and dependency inventory

Original source, templates, skills and documentation use the [MIT license](../LICENSE).
The local core needs Python 3.12 or newer on macOS or Linux and imports only
the [Python standard library](https://docs.python.org/3/license.html) plus
local modules. The interpreter and [Git](https://git-scm.com/about/free-and-open-source)
are separate tools. No third-party runtime, SDK, source, assets or dependency
tree is bundled. Host products and remote services have separate terms.
The CI workflow references pinned versions of [checkout](https://github.com/actions/checkout)
and [setup-python](https://github.com/actions/setup-python). Neither action
runs in the local product.

| Optional interface | License reviewed | How the interface is used |
|---|---|---|
| [Spec Kit](https://github.com/github/spec-kit/blob/425e9b14305d3e19547f36b9371c849c96fe6a74/LICENSE) | MIT | Original workflow overlay and local feature hash |
| [BMad Method](https://github.com/bmad-code-org/BMAD-METHOD/blob/466d3822ba28eeff215d08a52500b2aa4df06cf3/LICENSE) and [BMad Loop](https://github.com/bmad-code-org/bmad-loop/blob/85a98b28b8f7636c7be9e3fbc4ae2ae22b869a44/LICENSE) | MIT, separate trademark notices | Story snapshot and original plugin configuration |
| [Agent Relay CLI](https://github.com/AgentWorkforce/relay/blob/c62ad41536525a809b5b47bc9b8786d9f21b6e98/packages/cli/LICENSE) | Apache-2.0 | Optional subprocess call to an existing installation |
| [Ariadne](https://github.com/haha-systems/ariadne/blob/c5085585bcd10c81705f9c19addfc186297e949a/LICENSE) | Apache-2.0 | Read-only JSON proof input |

Names identify compatibility only. No endorsement or trademark clearance is
claimed. Recheck exact versions, terms and dependencies before distributing
any third-party code.

## Operational limits

This release targets a single trusted controller and one active order.
It cannot supervise independent controllers, confine unrestricted external
workers, authenticate a chat author, guarantee message delivery or measure
provider bills. The test suite exercises the host commands with synthetic
inputs, mock network responses and local subprocesses. Verify actual host
versions, permissions, delivery, isolation and repository protections in a
private test environment before relying on them. No automation publishes
the product or changes repository visibility.
