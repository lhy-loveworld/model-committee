# Codex host

## Select seats

- For Codex seats, prefer native subagents. Check that the host permits
  delegation and has enough free agents. Use `list_agent_models` if available
  to check a requested model or effort. Use host defaults unless the user
  specifies a supported setting. Two agents can use the same model.
- For CLI seats, run `python3 "<skill_dir>/scripts/cli_seat.py" probe --host codex`.
  Offer Claude Code (`claude`) and Gemini through Antigravity CLI (`agy`) when
  available. Match Gemini requests to the exact IDs in `agy.models`. If
  several variants match, ask the user to choose one. Set `model` to that ID.
- Keep Codex CLI (`codex`) hidden unless the user explicitly requests it.
  For that request, append `--include-host-cli` to the probe. A request for
  "Codex CLI" or "CLI only with Codex" selects the CLI. A request for
  "Codex" alone selects a native agent.
- Skip native tools for a CLI-only request. Skip the CLI probe and batch for
  a fully specified native-only committee. If a requested seat or setting
  is unavailable, explain the limit and ask how to proceed. Never switch
  backends silently. For an incomplete roster, ask for the missing choices
  with the host's picker or in chat.

## Prepare the workspace

Create one private directory per committee. For example, run this command once
and keep its printed path as `<SCRATCH>` for all rounds and follow-ups.

```sh
python3 -c "import tempfile; print(tempfile.mkdtemp(prefix='model-committee-'))"
```

Use a writable temporary location outside the project when possible. Otherwise
use a unique directory in the host's writable work area. Keep committee files
out of version control. If the directory disappears, report the lost state
and restore context from the conversation before starting fresh sessions.

## Dispatch each phase

1. Prepare the shared question or debate brief. For each native seat, send the
   **Independent answer** prefix plus the contents of `question.md` for R0,
   or the **Debate** prefix plus the contents of `brief_d<R>.md` for D1–D3.
   Resolve the seat, question, and round placeholders. Require read-only
   research and a Markdown reply. Give the agent the workspace path if its
   working directory differs. Keep scratch paths out of the prompt.
2. Start one native agent per new seat. Use the host's fresh-context option
   where available, such as `spawn_agent` with `fork_turns: "none"`. Retain
   each agent ID with its seat name. If inherited context would expose a
   peer's answer to the current question, report the issue before dispatch.
3. For later rounds and questions, send the assignment to the same agent ID.
   Use a tool that starts a new turn for idle agents, such as `followup_task`.
   Send only one assignment per seat per phase.
4. In the same turn, start one shared `run-batch` command if there are CLI
   seats. Include only those seats in the JSON manifest. Dispatch all seats
   before waiting for any reply.

## Wait and collect

- Keep the turn open. Wait for each native agent's final reply for the active
  phase. If `wait_agent` only reports a status change, collect the actual
  reply from the host's messages. As chair, save each complete native reply
  to `<SCRATCH>/q<N>/<phase>_<seat>.md`. Ignore interim status messages.
- If the shell returns a running session, wait for that same process to exit.
  For example, use `write_stdin` with empty input for an `exec_command` session.
  Check all CLI results and output files. Never restart a running batch.
- Follow the host's normal approval process for restricted operations. If a
  restriction remains or an agent fails, follow the shared failure procedure.
  Wait for all active seats before comparing results.

## Manage native seats

Keep agents for follow-ups. Direct a single-seat question to its stored ID.
When the user removes a seat or exits committee mode, release the affected
agents if the host supports it. If an agent is lost or a requested model change
requires a new agent, explain the loss of history. Use a fresh agent ID and
supply the relevant prior context when restarting that seat.
