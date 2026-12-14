# Model Committee for Codex and Google Antigravity

<p align="center">
  <img src="./assets/logo.svg" width="96" height="96" alt="Model Committee Logo" />
</p>

Use one skill to get independent answers from two or more participants.
The agent running the conversation chairs the committee. Each participant
occupies a **seat**. The chair compares the answers and moderates up to three
debate rounds. It reports a consensus or explains where the participants differ.

| Host (chair) | Preferred seats | External CLI options | Explicit request only |
| --- | --- | --- | --- |
| Codex | Native Codex subagents | Claude Code, AGY CLI for Gemini | Codex CLI |
| Antigravity | Native swarm models | Claude Code, Codex CLI | AGY CLI |

The chair does not vote. You can combine native and CLI seats. For example,
Codex can ask a native subagent, Claude Code, and Gemini to review the same
change. The chair hides its own CLI by default. Ask for “Codex CLI” in Codex
or “AGY CLI” in Antigravity to use a separate session on the host's CLI.
If the host cannot start a requested agent, the chair asks how to proceed.

## Installation

### Codex

Install the complete [skill folder](skills/model-committee) with its scripts
and references. In Codex, ask the skill installer to download that folder.

```text
$skill-installer Install https://github.com/lhy-loveworld/model-committee/tree/main/skills/model-committee
```

To test a branch, replace `main` in the URL with its commit SHA. For a manual
installation, run these commands from the root of the checkout. Choose one
[Codex skill location](https://developers.openai.com/codex/skills/).

```sh
# Make the skill available to your user account.
mkdir -p "$HOME/.agents/skills"
cp -R skills/model-committee "$HOME/.agents/skills/"
```

For a single project, copy the folder to
`<your-repo>/.agents/skills/model-committee/` instead. If the skill does not
appear in `/skills` in the Codex CLI, restart Codex.

### Antigravity

Use the Antigravity CLI to install the plugin.

```sh
agy plugin install https://github.com/lhy-loveworld/model-committee
```

You can also ask Antigravity to install the plugin from this repository or
clone it into your plugin directory.

```sh
git clone https://github.com/lhy-loveworld/model-committee ~/.gemini/config/plugins/model-committee
```

On Windows, use PowerShell.

```powershell
git clone https://github.com/lhy-loveworld/model-committee "$HOME\.gemini\config\plugins\model-committee"
```

If you already installed the standalone skill in
`~/.gemini/config/skills/model-committee`, keep only one copy active in
Antigravity.

## Set up CLI seats

Skip this step for a committee with only native agents. Each CLI seat needs
Python 3 and an installed, authenticated CLI on the host. The runner uses the
Python standard library.

| CLI | Sign in | Check status | Optional executable path |
| --- | --- | --- | --- |
| Codex CLI | `codex login` | `codex login status` | `CODEX_BIN` |
| Claude Code | `claude auth login` | `claude auth status` | `CLAUDE_BIN` |
| Antigravity CLI (AGY) | `agy login` | `agy login --status` | `AGY_BIN` |

The [runner](skills/model-committee/scripts/cli_seat.py) checks the path
overrides, `PATH`, and common installation locations. A Claude Desktop remote
SSH installation may supply a binary without a local login. Run the probe from
the repository root to check what the host can find.

```sh
python3 skills/model-committee/scripts/cli_seat.py probe --host codex
python3 skills/model-committee/scripts/cli_seat.py probe --host antigravity
```

Add `--include-host-cli` to include the host's CLI. Run `probe` without
`--host` to check all three CLIs. The probe only checks CLI seats. The
host supplies its own native agents.

The runner also checks `~/.gemini/bin/agy`. It uses `agy models` to list
model IDs. Choose an exact ID from `agy.models` when you need a specific
Gemini variant. Use a version of AGY that supports
[streaming JSON](https://antigravity.google/docs/cli/headless/),
`--disable-slash-commands`, and session-only `--settings`. The runner was
tested with AGY 1.5.30.

The runner also supports `run` for one seat, `run-batch` for parallel seats,
`status` to inspect stored sessions, and `reset` to remove session IDs.

The probe checks installation and login status. Each CLI still needs access to
its provider and local session storage. The host may ask for approval. Each
seat receives the question and relevant workspace context. Select CLIs and
models that you want to use with that information.

## Usage

In Codex, name the seats and ask a question in the same prompt.

```text
$model-committee Use Codex, Claude Code, and Gemini to review our database migration plan.
```

In Antigravity, you can combine swarm and CLI seats.

```text
/model-committee Use a Gemini swarm model and Codex CLI to compare two caching strategies.
```

To choose participants first, invoke the skill without a question. The chair
asks for the roster before starting work. You can also ask for a model
committee in plain language.

Follow-up questions use the current roster. You can change it or end the
committee at any time.

- “Add a separate Codex CLI seat.”
- “Switch Claude Code to sonnet.”
- “Ask just Codex CLI to expand on its second point.”
- “Exit committee mode.”

## How it works

```mermaid
flowchart TD
    Q["Question"] --> R0["Collect independent answers in parallel"]
    R0 --> Check{"Do all seats agree?"}
    Check -- Yes --> Consensus["Report consensus"]
    Check -- No --> Limit{"Three rounds complete?"}
    Limit -- No --> Debate["Share the answers and verify disputed claims"]
    Debate --> Check
    Limit -- Yes --> Split["Report the split and explain the trade-offs"]
```

- **Independent answers.** Each seat receives the same question. The chair
  withholds peer responses until all seats finish the first round.
- **Read-only research.** The chair instructs native seats to leave the project
  unchanged. The runner requests the Codex read-only sandbox and restricts
  Claude Code tools. AGY receives [session permission rules](https://antigravity.google/docs/permissions/?tab=cli)
  that deny file writes, commands, MCP calls, and browser actions. AGY seats
  require persistent sessions and do not accept extra CLI arguments.
- **Debate.** The chair shares the previous answers and remaining disputes.
  Seats verify claims and explain any changes. Agreement requires every
  seat to support the same recommendation.
- **Follow-ups.** The runner stores each CLI session ID under
  `<SCRATCH>/cli_sessions/` and resumes it across rounds and questions.
  The chair reuses native agent IDs. If a session is lost, the chair reports it.

The [shared instructions](skills/model-committee/SKILL.md) define the committee
protocol. The chair loads only the [Codex](skills/model-committee/references/codex.md)
or [Antigravity](skills/model-committee/references/antigravity.md) adapter for
the current host. Both use the same [templates](skills/model-committee/references/templates.md)
and Python runner.

## Testing

Run the tests from the repository root. They use mock CLIs and need no API keys.

```sh
python3 -m unittest discover -s tests -v
```
