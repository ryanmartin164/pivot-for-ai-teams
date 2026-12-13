# The Seldon Protocol · 0.1.0-rc.2

## Release note draft

A continuing architect can challenge a plan before and after implementation.
One project record connects the charter, individual decisions, work, checks,
independent review and recovery. A new agent can resume from a bounded packet.
The synthetic workshop exercise demonstrates an owner-approved change of course
after a successful technical check.

## Publication review

This source distribution is newly authored. Only entries in release-files.txt
are eligible. No operational project is included. Templates and the workshop
scenario are fictional. The archive contains no credential vault, local tracker,
session transcript, dependency cache or source repository metadata. The
managed dashboard is opt-in. The source contains public documentation links.

The release tool checks the exact tracked file inventory, walks reachable
history, rejects unlisted files, symlinks, binary data, large files, unexpected
links, common credential and personal-data patterns, and checks ZIP member
bytes. Review every file and commit manually as well. Automated patterns cannot
prove the absence of confidential material or identify every possible name.

From a clean source checkout with Git, run the following. The archive itself
can be used without Git. This build never pushes, tags or contacts GitHub.

~~~sh
python3 -m unittest discover -s tests -v
python3 examples/demo.py
python3 tools/release.py
~~~

## Dependency and license review

| Item | Use and distribution | Review |
|---|---|---|
| Project source, skill, tests, manifests and docs | Original text and code shipped in the source ZIP | MIT proposed. Confirm ownership and adopt license before publishing. |
| Python standard library | Local runtime and tests, no interpreter or libraries bundled | [Python license](https://docs.python.org/3/license.html). No third-party packages required. |
| Git | Local release inspection through the system command, no Git code shipped | [Git licensing](https://git-scm.com/about/free-and-open-source). No redistribution in this package. |
| Optional hosts and GitHub API | Separately provided services, no SDK or host runtime included | Subject to the operator's service agreements. No vendor assets or schema files redistributed. |

Review the import inventory and any new dependency on each release. The proposed
license is a recommendation for the owner. No trademark clearance is claimed.

## Remaining launch gates

1. Confirm the public name, repository slug, package names and licensing rights.
   The Seldon Protocol is the working title. Existing Seldon software creates
   potential confusion. The skill identifier stays vision-relay for compatibility.
2. Confirm authorship and license, inspect final files and credentials policy,
   then rebuild and test the exact renamed archive.
3. Repeat the field workflow using the packaged controller and synthetic data. Test on each intended host and a private disposable issue.
   A mock API test cannot demonstrate live permissions or installation.
4. Get explicit owner approval for the exact public repository, archive and
   announcement. Publish only the reviewed release after that decision.

This candidate handles a single serial order, local text checks and explicit
handoffs. It has no general-purpose sandbox, distributed consensus, identity
provider, live cost meter, unattended polling or guaranteed remote delivery.
