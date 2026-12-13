# Direct notices with Agent Relay

Use this optional adapter when the next participant needs a heads-up. A reviewer
can be notified about new evidence and the architect can be called back to
reconsider the plan. The project packet stays on the trusted controller.

A notice contains four fields. The protocol version, recipient role, topic and
opaque ID are its entire body. Relay also sees the sender, assigned agent name,
time and routing information. Choose neutral aliases. Never attach a packet,
draft, credential or private discussion. A message cannot approve, dispatch,
run a command, alter the tracker or authenticate its author to Seldon.

## Try it offline

Run from the unpacked release directory with an initialized project. Set
`project` to the project directory as in the [quick start](../README.md).
No Relay installation or network call is needed for a preview.

~~~sh
python3 -m integrations.messaging "$project" preview --to architect --topic attention
python3 -B -m unittest discover -s tests -p test_messaging.py -v
~~~

The tests exercise a local preview-to-receive loop and a simulated CLI. They
do not establish that a particular Relay workspace, account or model can
receive a message.

## Set up direct messages

The target is the [Agent Relay CLI 18.22.0 command contract](https://github.com/AgentWorkforce/relay/blob/c62ad41536525a809b5b47bc9b8786d9f21b6e98/packages/cli/README.md).
It is a separate [Apache 2.0 project](https://github.com/AgentWorkforce/relay/blob/c62ad41536525a809b5b47bc9b8786d9f21b6e98/packages/cli/LICENSE).
This distribution neither installs nor bundles it. Use an approved installation
of `agent-relay` with Node.js 22 or newer on a trusted PATH and a tested
private workspace. Review the provider's data handling and session-sharing
settings before connecting real agents.

- Configure RELAY_AGENT_TOKEN for sending and RELAY_WORKSPACE_KEY for directory
  lookup in a protected process environment. Ensure they belong to the same
  workspace. Set RELAY_BASE_URL explicitly to the intended HTTPS origin without
  a path or embedded credentials. Keep secrets out of commands and files.
- Use Agent Relay's own tools to verify the workspace, sender and exact recipient.
  The recipient must be registered under the assigned Seldon actor ID, such as
  `planner` for `architect`. Name equality alone cannot prove identity.
- The recipient needs access to its Relay inbox. This does not connect an
  ordinary ChatGPT project conversation. The existing offline inbox still works.

## Send exactly one notice

Preview the destination and body first. Use `attention` for any role, `review`
for the reviewer at the verified phase, `reconsider` for the architect at the
reflection phase, or `handover` for the orchestrator. Only after authorizing
this outbound message, set `confirm` to the local preview's `confirm` value.

~~~sh
python3 -m integrations.messaging "$project" preview --to architect --topic reconsider
python3 -m integrations.messaging "$project" send --to architect --topic reconsider --confirm "$confirm"
~~~

If the route credentials are missing there is no confirmation value. A changed
route, role assignment or project snapshot requires another preview. The adapter
uses a temporary working directory and the CLI's non-interrupting wait mode.
It attempts one DM, records no transcripts and never retries automatically.
`queued_unconfirmed` means Relay reports enqueue. Verify consumption separately
with `agent-relay message inbox get_readers "$message_id"`. A timeout, unexpected
receipt or recipient-resolution failure may occur **after** the provider has
queued the DM. Check the inbox before deciding what to do next.

## Receive without executing

The recipient can use `agent-relay message inbox check --limit 20`. Pass only
the selected DM's JSON text to the trusted operator for checking. Keep the
rest of the inbox private. The following command reads just the body from a
local file.

~~~sh
python3 -m integrations.messaging "$project" receive --to architect < notice.json
~~~

The adapter rejects modified, stale, duplicate and misdirected notices.
An advisory result invites a fresh packet read. Verify the sender separately.
A material observation or objection must still reach the controller via the
appropriate role's ordinary actions. Read the current packet even if a notice
is stale. Never infer permission or completion from delivery.

The controller directory contains empty `notice-attempt-*` and `notice-seen-*`
markers. One controller accepts one send attempt and one local receipt per
addressed topic and snapshot. Preserve these markers across operator handoffs.
A marker proves an attempt only. No cross-machine exactly-once guarantee is
possible from local files. Work must remain recoverable if Relay is offline.
