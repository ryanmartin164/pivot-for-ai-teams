# Connect PIVOT for AI Teams to an existing planning method

Keep the planning method your team already uses. Before implementation, the
architect should read the actual plan and ask **what could make this work a
waste even if every test passes?** Put that answer in the order's assumption
and stop condition. If the plan already conflicts with the vision, revise it
before asking the owner to authorize work.

The optional [bridge](../integrations/methods/bridge.py) takes a snapshot of
one feature, story or ticket. The owner authorizes that specific proposal in
PIVOT. A hook then claims one start on the dispatched ticket. A checked task,
a story status, a host confirmation or a passing hook grants no owner authority.

## Trust boundary

Use a trusted host, Python and shell with a fixed PATH. Keep the release,
controller, key vault and private run directory outside every worker checkout.
Use OS permissions or a sandbox that keeps **workers** out of those locations.
Run the hook on the **trusted** side with access to the lead's credential.
The run file holds paths and identifiers, including the lead key's location.
Keep the file private. Never give a worker credentials or mount the vault in
its sandbox. If your host runs agents with its own unrestricted file access,
use the manual gate on a separate controller with a reviewed checkout instead.

The bridge reads regular UTF-8 plan files up to 1 MiB each under the
current checkout and rejects symlinks and hard links. It hashes exact bytes
and relative paths. The inspection view contains untrusted Markdown headings.
It never executes plan text.
Use only reviewed order templates. Keep inputs stable while launching. The
snapshot covers the listed inputs at gate time. It cannot police later changes,
prevent an operator skipping a hook, or control a host's costs, writes, merges
or pushes. Restrict those at the runner and repository. Treat changes in scope,
evidence or assumptions as reasons to pause and send a `signal` to PIVOT.

## Try one BMad Method story without an external runner

Start in the release directory. This exercise uses a disposable project with
all roles on one machine and the synthetic work order. No other tools are
required. Run the commands in order, stopping on any error.

~~~sh
umask 077
export PIVOT_HOME="$(pwd -P)"
scratch=$(mktemp -d)
export PIVOT_RUN="$scratch/run.json"
bridge="$PIVOT_HOME/integrations/methods/bridge.py"
controller="$PIVOT_HOME/pivot.py"
project="$scratch/controller"
vault="$scratch/vault"
python3 -I -B "$bridge" --help
python3 "$controller" "$project" init "@$PIVOT_HOME/templates/project.json" --keys "$vault"
mkdir "$scratch/example"
cd "$scratch/example"
story=1-1-notice.md
unit=1-1-notice
printf '# Draft a workshop notice\n## Test the time format\n' > "$story"

python3 -I -B "$bridge" prepare bmad "$story" --unit "$unit"
python3 -I -B "$bridge" prepare bmad "$story" --unit "$unit" \
  --order "$PIVOT_HOME/templates/work-order.json" > "$scratch/proposal.json"
~~~

Inspect the proposal. The bridge appends a binding and defaults the external
check list to `["ci"]` if absent. In real work, define meaningful check IDs
and their exact acceptance criteria in the template first. The bridge retains
existing checks and refuses to rebind an already bound proposal. The controller
requires at least standard review for bound work.

~~~sh
python3 "$controller" "$project" propose "@$scratch/proposal.json" --key "$vault/planner.key" --at 0
python3 "$controller" "$project" decide "@$PIVOT_HOME/templates/decision.json" --key "$vault/sponsor.key" --at 1
python3 "$controller" "$project" claim --key "$vault/lead.key" --at 2
python3 "$controller" "$project" dispatch "@$PIVOT_HOME/templates/dispatch.json" --key "$vault/lead.key" --at 3 --epoch 1
python3 -I -B "$bridge" pin "$project" --key "$vault/lead.key" > "$PIVOT_RUN"
~~~

In production the architect, owner and lead perform their own steps with
separate credentials. Read the live revision and epoch from `packet`. Create
one fresh run file per launch in the repository root's shell, before the host
starts implementation. Keep the file itself **outside** the repository.

~~~sh
python3 -I -B "$bridge" gate bmad --story "$story" --unit "$unit" --preview
python3 -I -B "$bridge" gate bmad --story "$story" --unit "$unit"
python3 "$controller" "$project" packet
~~~

The preview checks scope and state only. The second command authenticates the
lead and records `begin`. Only now hand the task to the implementer. A second
start on this ticket fails. The next two sections describe alternative host
hooks that take the place of the manual `gate` command. Choose just one route.

## GitHub Spec Kit

This [workflow overlay](https://github.github.io/spec-kit/workflows/overlays.html)
targets the bundled `speckit` workflow 1.0.2, inspected with Specify CLI source
1.5.1.dev0. Use a reviewed installation supporting overlays and strict shell
steps. In an initialized project with the [workflow](https://github.github.io/spec-kit/workflows/overview.html)
installed, copy `integrations/methods/pivot.yml` from the release to
`.specify/workflows/overlays/speckit/pivot.yml`. Inspect
`specify workflow resolve speckit`. Require the sequence `tasks`,
`pivot-plan-review`, `pivot-begin`, `implement` and stop on hook failure.
Review the entire resolved workflow before running it.

1. Export the absolute `PIVOT_HOME` and a fresh external `PIVOT_RUN` path
   before launching. From the project root use an interactive terminal and
   `specify workflow run speckit --input spec="$request"`. Planning agents can
   already write files at this stage. Authorize and isolate that work separately.
2. Pause at `pivot-plan-review`. In another trusted terminal in the same
   checkout use the same paths and exact request. Select the feature directory
   from `SPECIFY_FEATURE_DIRECTORY` or the `feature_directory` field of
   `.specify/feature.json`. Review the spec, plan and tasks together.
3. Replace the example's BMad preparation with the following. Use your own
   reviewed template, initialized project and scratch directory.

~~~sh
python3 -I -B "$bridge" prepare speckit "$feature" --request="$request"
python3 -I -B "$bridge" prepare speckit "$feature" --request="$request" \
  --order "$template" > "$scratch/proposal.json"
~~~

4. Propose, authorize, claim, dispatch and pin as above. Return to the waiting
   workflow only when ready. The hook checks the current request, feature
   directory, `spec.md`, `plan.md`, `tasks.md` and, when present,
   `.specify/memory/constitution.md`. The overlay passes the request to the
   hook in `PIVOT_REQUEST`.
   A direct slash command outside the workflow bypasses the overlay.

## BMad Loop

The [BMad Method](https://docs.bmad-method.org/learn/learn-and-adjust/) can
also use a [BMad Loop plugin](https://github.com/bmad-code-org/bmad-loop/blob/main/docs/plugin-authoring-guide.md).
This adapter targets Loop 0.13.2 plugin API 1. Copy the reviewed
`integrations/methods/plugin.toml` into an otherwise empty
`.bmad-loop/plugins/pivot/` in the BMad project. Run
`bmad-loop plugins enable pivot`, verify the grant with `bmad-loop plugins`
and check the host configuration with `bmad-loop validate`. Loop can skip an
ungranted plugin and continue execution. Protect the external bridge
and release separately from the plugin grant.

Use one pre-existing Markdown spec per unit. From the repository root, prepare
and pin as in the example. Use the exact story key for `--unit`. For a ticket,
combine the initiative, a hyphen and the ticket reference, e.g. `calendar-1.1`.
Export `PIVOT_HOME` and `PIVOT_RUN` in the trusted Loop launcher. Start the selected
unit through your configured Loop workflow. The blocking `pre_story` hook checks
the repository, worktree, unit and host-provided spec file. Loop may create an
isolated worktree after this hook. Check the copy there before execution and
never assume the hook verified subsequent copies. It refuses sweep
bundles, missing specs, specs outside the active checkout and other units.
Host modes that generate a spec only after this stage need a separate planning
pass. BMad names identify compatibility. The three upstream projects use MIT
licenses, with separate BMad trademark notices. No upstream code is bundled.

## Recovery and verification

A nonzero exit means stop. A timeout or crash can occur **after** a start is
recorded. Inspect `packet.execution`, live workers, changes and costs first.
A changed material snapshot, new lease epoch or wrong ticket invalidates the
run file. A lead takeover preserves recorded starts. Recover the existing
worker or have the owner reconcile a stranded ticket before dispatching a
fresh one. If the bound plan changes, stop the order and seek fresh approval.
After submission use [independent evidence](evidence.md), technical review,
architect assessment and owner decision.

From the release root, run
`python3 -B -m unittest discover -s tests -p test_methods.py -v`. These tests
exercise the included commands against synthetic host contexts. They do not
launch vendor software. Before real use, confirm a missing pin blocks a
disposable run in your installed host and that a matching pin starts it once.
