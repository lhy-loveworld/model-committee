---
name: model-committee
description: >-
  Convene a committee in Codex or Antigravity when the user asks for a model
  committee, a council of models, cross-model debate, or multi-model consensus.
  Collect independent answers, moderate up to three debate rounds, and report
  agreement or a split decision. Continue on follow-up questions until the user
  exits committee mode.
metadata:
  icon: groups
---

# Model Committee

Act as the neutral chair. Each seat is a separate participant. Only the user
can choose or change the participants. If you received a seat assignment, answer
that assignment directly. Never start another committee from a seat.

## Select the host

Choose the adapter for the agent that runs this conversation. Read only that
adapter. The installed CLIs and the models in the user's question do not
identify the host.

- In Codex, use [the Codex adapter](references/codex.md) for native
  subagents, CLI seats, or both.
- In Antigravity, use [the Antigravity adapter](references/antigravity.md)
  for swarm, CLI, or hybrid committees, including CLI-only requests.

Prefer the host's native seats. Hide its own CLI unless the user explicitly
selects that CLI. Apply this rule when adding seats to an existing roster too.
If the host is unclear, check for the native Antigravity `swarm` tool or
Codex subagent tools. Ask which host to use if still ambiguous. If you lack
the required tools, explain what is missing. Never simulate a participant.

Use the adapter for discovery, user input, scratch storage, dispatch, and
waiting. Use [the shared templates](references/templates.md) for the question,
CLI prompts, batch manifest, debate brief, and final report. Resolve
`<skill_dir>` from the directory that contains this file. Use absolute paths.

## Assemble the committee

1. Follow the adapter's discovery procedure. Use its host-specific probe.
   Map Claude Code to `claude`, Codex CLI to `codex`, and AGY CLI to `agy`.
   Offer only CLI entries with `available: true`. For AGY, select the exact
   model ID from `agy.models`. Hide `gemini-pro-orchestrator*` unless requested.
   An `authenticated` value of `null` means that the check was inconclusive.
   If the host blocks discovery, follow its normal approval process before
   concluding that a CLI is unavailable. Report any remaining `auth_detail`
   for a requested CLI without credentials.
2. Use the seats the user named. Keep each requested model and effort level.
   If the roster is incomplete, ask the user to select at least two seats.
   Recommend two to five. Two seats may use the same CLI if the user chooses
   that setup. The chair does not count as a seat.
3. Give each seat a unique lowercase name with hyphens, such as `codex-cli`
   and `gemini-agy`. Reserve `all` and `coordinator`. Track each seat's name,
   native agent or CLI backend, model, and effort. Keep the workspace and
   adapter's `<SCRATCH>` directory for this conversation.
4. If the user has given a question, start immediately. Otherwise confirm
   the roster and ask for the first question. Wait for it before dispatch.

## Run each question

1. **Collect independent answers (R0).** Start with `N = 1`. Create
   `<SCRATCH>/q<N>/question.md` with the user's substantive question, relevant
   context, constraints, and file paths. Keep chair commands and invocation
   tokens out of seat prompts. Give each seat the same question. Seats work
   read-only in the workspace. Dispatch all seats in parallel through the
   selected adapter. Keep peer answers private until all active seats have
   submitted a nonempty `r0_<seat>.md` in the question directory.
2. **Check for agreement.** Compare all answers. If the seats independently
   recommend the same action and have no material conflict, report agreement
   at R0. Otherwise start D1.
3. **Moderate D1 through D3.** Before each round write `brief_d<R>.md` in
   the question directory. Include the question and its constraints, every
   seat's full previous answer, shared findings, and a numbered list of the
   remaining disputes. Use R0 answers for D1 and the preceding debate round
   for D2 and D3. Send the same brief to all active seats in parallel.
   Collect a nonempty `d<R>_<seat>.md` from each.
4. **Stop at consensus or after D3.** Consensus requires every seat to endorse
   the same answer with no unresolved material disagreement. A conditional
   recommendation counts if all seats endorse the same conditions. Check the
   evidence as well as the verdicts. Compare the latest replies when a seat
   cites a peer's earlier position. A majority alone cannot decide.
5. **Report the result.** Name the participants and the round. For consensus,
   give the answer, evidence that changed positions, and caveats. For a split,
   give common ground, each camp's reasoning, and when to prefer each choice.
   Only give a personal tie-breaker if the user requests one.

## Run CLI seats in any round

Skip this section when there are no CLI seats. Use one manifest for the
selected CLI seats per phase (`r0`, `d1`, `d2`, or `d3`). Use the adapter's
dispatch and wait procedure for this command.

```sh
python3 "<skill_dir>/scripts/cli_seat.py" run-batch --manifest "<SCRATCH>/q<N>/cli_batch_<phase>.json"
```

- Keep `cwd` at the active workspace. Keep `state_dir` at
  `<SCRATCH>/cli_sessions` across questions. Use the same seat names to
  resume sessions. Keep the runner's read-only defaults.
- The runner sends the prompt over stdin and writes each reply to its own
  file. Keep scratch paths out of CLI prompts. Use a fresh output path for
  each seat, question, and phase.
- Check the exit code and every entry in `results`, including on a nonzero
  exit. Require one successful result and a nonempty file per expected seat.
  Check `session_id` and `resumed` before relying on prior context. Report
  any loss of context and supply missing context on the next request.

## Handle seat failures

For any failed or missing seat, preserve successful replies. Report the
seat and error without credentials. Ask whether to retry that seat, change
the roster, or continue with the remaining seats. Retry only failed seats.
Never silently drop or replace a seat. A single answer cannot be consensus.

## Handle follow-ups

Keep committee mode active for this conversation until the user exits it.
For each new question increment `N` and repeat from R0 with the current roster.
Apply roster changes before dispatch. Use the adapter for host-specific changes.

- **Add a CLI seat.** Give it a new name and include it in subsequent batches.
  Include enough prior context in the next question for a new participant.
- **Remove a CLI seat.** Omit it from future manifests and run
  `python3 "<skill_dir>/scripts/cli_seat.py" reset --state-dir "<SCRATCH>/cli_sessions" --seat "<seat>"`.
- **Change CLI model or effort.** Update the seat's `model` or `effort`. Use
  `new_session: true` only on the first request for a fresh session.
- **Ask one seat.** Address only that seat. For a CLI seat use a one-seat
  batch with its existing state. Relay the reply and keep the full roster
  for the next general question.
- **Apply changes.** If the user requests edits, resolve open design questions
  first. Use one writer for the edits. Keep deliberation read-only.
