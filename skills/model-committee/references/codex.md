# Codex host

Codex chairs a CLI-only committee. The chair runs the shared Python helper
through the shell. Each seat uses its own `claude -p` or `codex exec` session.
Use the host's normal shell and file tools. No swarm or message board is needed.

## Select seats

Run the shared CLI probe. It checks installed programs and sign-in status.
It does not list the models an account can access. Use CLI defaults unless the
user specifies a model or effort. If the user requests an unsupported backend,
explain the limitation and ask which available seats to use.

If the user has not selected seats, list the available CLIs and ask for a
roster in one question. Use a picker if available or ask in chat. If only one
CLI is available, offer two named sessions on that CLI. Explain when both would
use the same model. If neither is available, report the probe results and stop.

## Prepare the workspace

Create one private directory for this committee. For example, run the following
command once and keep its printed path as `<SCRATCH>` for all rounds and
follow-ups in this conversation.

```sh
python3 -c "import tempfile; print(tempfile.mkdtemp(prefix='model-committee-'))"
```

Use a writable temporary location outside the project when possible. If the
host restricts file access, use a unique directory under its writable work
area. Keep prompts and session files out of version control. If the directory
disappears, tell the user that the session state is lost and restore context
from the conversation before starting fresh sessions.

## Dispatch and wait

1. Write the question or brief and the shared batch manifest with file tools
   or a shell command. Encode the manifest with a JSON writer. Preserve spaces
   in paths and line breaks in prompt text.
2. Run the shared `run-batch` command once per phase. The helper starts the
   seats in parallel. Allow the configured timeout plus process startup time.
3. If the shell returns a running session, wait on that same session until
   the process exits. For example, use `write_stdin` with empty input when
   `exec_command` returns a session ID. Keep the turn open. Do not launch
   another batch or rely on an automatic wake-up.
4. Inspect the batch results and read the reply files. Return to the shared
   agreement check. For a denied command, network restriction, or inaccessible
   session store, use the host's normal approval flow if available. If the
   restriction remains, report it as a seat failure.
