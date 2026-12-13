# Optional host packages

From the release root, run the following with a new output directory.

~~~sh
python3 tools/bundle.py dist/hosts
~~~

Each host folder contains the same portable [Agent Skills](https://agentskills.io/specification)
instructions. These packages add no remote access or automatic execution. Use
either a standalone skill or the appropriate plugin. Check for an existing copy
before installing. Remove only the folder you added to uninstall. Test on the
synthetic project in a fresh session before connecting real work.

| Host | Installation or handoff |
|---|---|
| ChatGPT | Paste [PROJECT.md](../integrations/chatgpt/PROJECT.md) into a private [Project](https://help.openai.com/en/articles/10169521-projects-in-chatgpt). Provide a checked inbox and relevant template. The chatgpt folder also contains the skills-only plugin for supported distribution channels. |
| Codex | Place the pivot-for-ai-teams folder from codex/skills in the repository's .agents/skills directory. Start a fresh session and explicitly select the skill. The codex package also has a root plugin.json. |
| Claude Code | Start Claude Code with the generated claude-code directory using --plugin-dir or place its skill under .claude/skills. Confirm the loaded skill list. |
| OpenClaw | Copy the openclaw skill into the selected workspace's skills directory. [Notes](../integrations/openclaw/README.md) |
| Hermes | Copy the hermes skill into the selected profile's skills directory. [Notes](../integrations/hermes/README.md) |

The OpenAI packages use the [Agent Plugins manifest](https://agent-plugins.org/specification)
and the [current OpenAI packaging guide](https://developers.openai.com/plugins/build/plugins).
See [skill locations](https://learn.chatgpt.com/docs/build-skills),
[Claude skills](https://code.claude.com/docs/en/skills) and
[Claude plugins](https://code.claude.com/docs/en/plugins).
OpenClaw and Hermes use skill folders without a native code plugin.
Packaging alone does not install, publish or certify anything.

## GitHub Mission Control

The dashboard is generated after each change. For a repository view copy only
the inspected .pivot/MISSION_CONTROL.md to a permitted Markdown location.
The optional GitHub adapter updates one existing, dedicated issue. No account,
repository, issue, board, workflow, token or push is created by the controller.

1. Leave github_issue null for local use. For an approved deployment, have the
   owner create a dedicated issue titled exactly "Mission Control [managed]".
   The entire body will be replaced. Configure the exact repository and number
   in the project configuration before initialization, for example "sample/work#9".
2. Refresh and inspect MISSION_CONTROL.md, its SHA-256 file and the target. Only
   ordinal numbers, phases, checks, review status, direction and budget counters
   are included. Counts may themselves be sensitive. Never share the full inbox
   publicly. Review publication independently from approval of an order.
3. Only after explicit permission, provide GITHUB_TOKEN through a secure process
   environment with issues write access limited to the target repository.
   The owner runs the following with the reviewed revision and digest.

~~~sh
python3 pivot.py "$project" publish "{\"sha256\":\"$reviewed_digest\"}" --key "$vault/sponsor.key" --at "$reviewed_revision"
~~~

The adapter uses the [GitHub Issues API](https://docs.github.com/en/rest/issues/issues).
It reads the issue, rejects pull requests and unexpected titles, skips identical
bodies and checks the returned update. It follows no redirects. A network failure
can leave the remote outcome unknown. Inspect before retrying. Keep the issue
dedicated to the adapter. Human edits to its body can be lost. Save the receipt
privately. Publication does not change project state. There is no reverse sync
or automated GitHub Projects administration.

## Enforce acceptance before a handoff

On the trusted controller, build a JSON target from the independently
expected order ID, artifact SHA-256 and, when pinned, commit SHA. Verify
the artifact bytes yourself. For example, an unpinned target can use this
shape with the example digest replaced.

~~~json
{"order":"notice-2","sha256":"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"}
~~~

Run `python3 pivot.py "$project" gate @target.json` directly before using
the artifact. Stop on a nonzero exit. A fresh acceptance must match every
field. Compare the expected target from the release process with PIVOT.
Copying the current packet's acceptance back into the gate would miss an
unintended change to the release target. A successful read reserves no lock
on later external actions.

## Optional GitHub commit status

This is separate from the dashboard. Add `"status_repo": "sample/work"` to
the private project configuration before initialization. Use an order that
pins an existing commit and defines required external checks. Verify the
repository, checkout, manifest and logs before acceptance. The status is
pending during review, success on current acceptance and failure on a stopped
order. A status does not by itself prevent merging.

~~~sh
python3 pivot.py "$project" status-preview
~~~

Read the target repository, commit, revision and entire body. To send this
one status, use the preview's sha256 for reviewed_digest and its revision
for reviewed_revision. The owner supplies GITHUB_TOKEN with commit statuses
write access to only this repository through a protected environment.

~~~sh
python3 pivot.py "$project" publish-status "{\"sha256\":\"$reviewed_digest\"}" --key "$vault/sponsor.key" --at "$reviewed_revision"
~~~

The adapter makes a single [commit status request](https://docs.github.com/en/rest/commits/statuses).
A network error can leave a status on GitHub. Check before retrying.
For GitHub enforcement, configure [protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)
to require `pivot/acceptance` from a trusted source, restrict bypasses and
separate the publisher credential from workers. Test the protection in a
disposable branch. Restrict all other actors who could set the same status.

**A status is a snapshot.** A later local decision cannot automatically
revoke a previously posted success. Publish pending before reconsidering the
same commit. Recheck the current local gate and head commit at release time.
Avoid reusing a status context across unrelated projects on the same commit.

## Connect other tools

- [Spec Kit workflows, BMad Method stories and BMad Loop](methods.md)
- [Direct Agent Relay notices](messaging.md)
- [Ariadne proof and independently observed test results](evidence.md)
