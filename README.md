# The Seldon Protocol

**Your AI agents finished every task. Did they solve the problem?**

Our vision is for every AI project to have an architect who stays through
the build, remembers who the work is for, and challenges the plan when
the evidence changes. You decide when to change course.

[Read the vision and why this exists](VISION.md)

**The Seldon Protocol** is a model-agnostic governance layer for AI development.
Keep your existing planning method and coding tools. One local controller
records the user outcome, the work you authorized and the evidence for each
decision. When a key assumption changes, any participant can pause the work.
The architect recommends whether to continue, pivot or stop. You decide.

An architect in ChatGPT, a coding agent in a terminal and a reviewer from
another provider can share a project without sharing a conversation. If a
session ends, a replacement can recover the exact ticket, draft and next step.

| If you already use | What Seldon adds |
|---|---|
| A plain task list | [One approved work order at a time](docs/protocol.md), with a cap and a reason to reconsider |
| Spec Kit or BMad | [A check before implementation](docs/methods.md) that the plan still matches what the owner approved |
| Agent Relay | [Direct notices](docs/messaging.md) that point agents back to current project decisions |
| Ariadne or a separate test runner | [Evidence checks](docs/evidence.md) against the exact submission and required tests |
| GitHub | [A minimal dashboard and commit status](docs/integrations.md) under owner control |

## Try it in one minute

Use macOS or Linux with Python 3.12 or newer. Run from the unpacked folder.
No dependency install, account, API key or network connection is needed.

~~~sh
python3 examples/demo.py
python3 examples/strategic.py
python3 -m unittest discover -s tests -v
~~~

Watch for **BLOCKED**. A workshop announcement includes the requested name
and time. A remote visitor could still miss it. After two agent handoffs,
the architect challenges the original premise. The owner stops that order,
approves a new goal and accepts a separate draft with a time zone. The
demo uses scripted actors and a new worker process. It makes no claim about
how a live model or a real visitor would respond. [View its Mission Control dashboard](docs/mission-control.md).

The [second exercise](docs/strategic-demo.md) runs code from a fixed example
twice, using three boundary cases and 648 calendar comparisons. The hour is
correct in every case. A visitor could still turn up a day late. The owner
accepts the arithmetic helper and leaves the visitor-facing question open.

## Choose how much review the work needs

**Standard** work goes through verification, a separate technical review and
an architect's assessment. **Strategic** work adds independent reproduction,
a concrete failure scenario and the next experiment. **Lightweight** review
is available for explicitly allowed one-unit text edits. Every mode needs
owner authorization and a separate acceptance decision. New risks and failed
checks can increase the level of review during the work.

## Start a project

Use a private, trusted controller machine. The following commands create
temporary, synthetic records for practice. For ongoing use choose durable,
backed-up locations and edit a copy of templates/project.json first. Keep the
vault outside project folders, repositories and cloud sync. Never share it.

~~~sh
practice=$(mktemp -d)
project="$practice/work"
vault="$practice/vault"
python3 relay.py "$project" init @templates/project.json --keys "$vault"
python3 relay.py "$project" propose @templates/work-order.json --key "$vault/planner.key" --at 0
python3 relay.py "$project" packet
~~~

Read the work order. Only the human owner should issue the next command.
It approves this practice draft, with its particular checks and spending cap.

~~~sh
python3 relay.py "$project" decide @templates/decision.json --key "$vault/sponsor.key" --at 1
python3 relay.py "$project" claim --key "$vault/lead.key" --at 2
python3 relay.py "$project" dispatch @templates/dispatch.json --key "$vault/lead.key" --at 3 --epoch 1
python3 relay.py "$project" submit @templates/submission.json --key "$vault/builder.key" --at 4
python3 relay.py "$project" verify --key "$vault/lead.key" --at 5 --epoch 1
python3 relay.py "$project" review @templates/review.json --key "$vault/critic.key" --at 6
python3 relay.py "$project" assess @templates/assessment.json --key "$vault/planner.key" --at 7
~~~

The last step recommends a pivot. Stop and ask the owner. For a real handoff
use the current packet's revision and lead epoch. Never blindly retry a command
against a newer revision. If Python is installed under a versioned name, use
that interpreter consistently. Removing the unpacked code leaves project files
and the vault untouched. Back up both separately before retiring the controller.

## Put ChatGPT in the architect's chair

Use the [project instructions](integrations/chatgpt/PROJECT.md) and a
privacy-checked copy of the current .relay/INBOX.md. Start with this question.

> If everything on this work order passes, how could the user still lose?
> What is the smallest change we should test before we spend more?

Discuss it first. Save the final JSON reply as answer.json locally, then have
the trusted operator import it under the architect's role.

~~~sh
python3 relay.py "$project" reply @answer.json --key "$vault/planner.key"
~~~

The operator checks the author and contents before import. The controller
checks role, project snapshot and revision. It cannot prove who wrote a reply.
A read-only architect needs neither a shell nor a credential.

## Guides

- [Operating model and recovery](docs/architecture.md)
- [Actions, role transfers and evidence](docs/protocol.md)
- [Host packages and GitHub Mission Control](docs/integrations.md)
- [Release checks, dependencies and limits](docs/release.md)
- [MIT license](LICENSE)

Version 1.0 uses one trusted controller on macOS or Linux. A submission can
be a small text artifact or a manifest for a larger, pinned Git commit. The
controller never runs submitted code, starts paid agents or publishes by
default. Isolate workers and keep the controller and credentials separate.
