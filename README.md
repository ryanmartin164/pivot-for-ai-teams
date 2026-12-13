# The Seldon Protocol

**Your AI agents finished every task. Did they solve the problem?**

Our vision is for every AI project to have an architect who stays through
the build, remembers who the work is for, and challenges the plan when
the evidence changes. You decide when to change course.

[Read the vision and why this exists](VISION.md)

The architect stays with the project. A builder can deliver exactly what was
requested, a verifier can pass it, and an independent reviewer can confirm the
result. The architect still has to explain whether the result serves the user.
The human owner decides what happens next.

This local release candidate coordinates a single active work order using plain
files and Python. Use ChatGPT to explore alternatives, a coding agent to do
bounded work and a different agent to challenge it. You can change providers
between steps. All participants can flag a reason to pause.

## Try it in one minute

Use macOS or Linux with Python 3.12 or newer. Run from the unpacked folder.
No dependency install, account, API key or network connection is needed.

~~~sh
python3 examples/demo.py
python3 -m unittest discover -s tests -v
~~~

Watch for **BLOCKED**. A workshop announcement includes the requested name
and time. A remote visitor could still miss it. After two agent handoffs,
the architect challenges the original premise. The owner stops that order,
approves a new goal and accepts a separate draft with a time zone. The
demo uses scripted actors and a new worker process. It makes no claim about
how a live model or a real visitor would respond.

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
- [Proposed license](LICENSE.proposed.md)

This candidate is for a trusted operator and small text deliverables. It does
not run arbitrary commands, spawn paid agents or publish by default. Use an
isolated account for each untrusted worker and keep the controller separate.
