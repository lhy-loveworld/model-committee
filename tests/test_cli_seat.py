#!/usr/bin/env python3
"""Unit tests for skills/model-committee/scripts/cli_seat.py using mock CLIs."""

from __future__ import annotations

import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
CLI_SEAT = REPO_ROOT / "skills" / "model-committee" / "scripts" / "cli_seat.py"


def _make_executable(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


MOCK_CLAUDE = textwrap.dedent(
    """\
    #!/usr/bin/env python3
    import json, os, sys, time
    from pathlib import Path

    args = sys.argv[1:]
    if args == ["--version"]:
        print("claude 2.1.0-mock")
        sys.exit(0)
    if args == ["auth", "status"]:
        auth_mode = os.environ.get("MOCK_CLAUDE_AUTH", "logged_in")
        if auth_mode == "logged_out":
            print('{"loggedIn":false,"authMethod":"none"}\\nB')
        else:
            print('{"loggedIn":true,"authMethod":"claude.ai"}\\nB')
        sys.exit(0)

    delay = float(os.environ.get("MOCK_CLAUDE_DELAY", "0"))
    if delay > 0:
        time.sleep(delay)

    log_file = os.environ.get("MOCK_CLAUDE_LOG")
    prompt = sys.stdin.read()
    record = {
        "args": args,
        "prompt": prompt,
        "cwd": os.getcwd(),
        "claudecode_env": os.environ.get("CLAUDECODE"),
    }
    if log_file:
        with open(log_file, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\\n")

    mode = os.environ.get("MOCK_CLAUDE_MODE", "ok")
    if mode == "is_error":
        print(json.dumps({"is_error": True, "result": "Quota exhausted", "session_id": "sess-err"}))
        sys.exit(0)
    if mode == "nonzero":
        print("auth failed", file=sys.stderr)
        sys.exit(2)

    resume_id = None
    if "--resume" in args:
        resume_id = args[args.index("--resume") + 1]

    session_id = resume_id or "claude-sess-001"
    if mode == "leading_warning":
        print("WARNING: non-json prelude line")
    print(
        json.dumps(
            {
                "type": "result",
                "is_error": False,
                "session_id": session_id,
                "result": f"## Core Verdict\\nClaude mock reply (resumed={bool(resume_id)}).\\n\\nPrompt len={len(prompt)}",
            }
        )
    )
    """
)


MOCK_CODEX = textwrap.dedent(
    """\
    #!/usr/bin/env python3
    import json, os, sys, time
    from pathlib import Path

    args = sys.argv[1:]
    if args == ["--version"]:
        print("codex-cli 0.99.0-mock")
        sys.exit(0)
    if args == ["login", "status"]:
        auth_mode = os.environ.get("MOCK_CODEX_AUTH", "logged_in")
        if auth_mode == "logged_out":
            print("Not logged in")
            sys.exit(1)
        print("Logged in using ChatGPT")
        sys.exit(0)

    delay = float(os.environ.get("MOCK_CODEX_DELAY", "0"))
    if delay > 0:
        time.sleep(delay)

    # Enforce real Codex CLI quirk: reject --sandbox when `resume` subcommand is used.
    if "resume" in args and ("--sandbox" in args or "-s" in args):
        print("error: unexpected argument '--sandbox' found", file=sys.stderr)
        sys.exit(2)

    log_file = os.environ.get("MOCK_CODEX_LOG")
    prompt = sys.stdin.read()
    record = {
        "args": args,
        "prompt": prompt,
        "cwd": os.getcwd(),
    }
    if log_file:
        with open(log_file, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\\n")

    mode = os.environ.get("MOCK_CODEX_MODE", "ok")
    if mode == "turn_failed":
        print(json.dumps({"type": "thread.started", "thread_id": "codex-thread-err"}))
        print(json.dumps({"type": "turn.failed", "error": {"message": "Rate limit exceeded"}}))
        sys.exit(1)

    is_resume = "resume" in args
    thread_id = args[args.index("resume") + 1] if is_resume else "codex-thread-001"

    reply = f"## Core Verdict\\nCodex mock reply (resumed={is_resume}).\\n\\nPrompt len={len(prompt)}"

    if "-o" in args and mode != "skip_o_file":
        out_path = Path(args[args.index("-o") + 1])
        out_path.write_text(reply, encoding="utf-8")

    print(json.dumps({"type": "thread.started", "thread_id": thread_id}))
    print(json.dumps({"type": "turn.started"}))
    print(
        json.dumps(
            {
                "type": "item.completed",
                "item": {"id": "item_1", "type": "agent_message", "text": reply},
            }
        )
    )
    print(json.dumps({"type": "turn.completed"}))
    """
)


MOCK_AGY = textwrap.dedent(
    """\
    #!/usr/bin/env python3
    import json, os, sys

    args = sys.argv[1:]
    mode = os.environ.get("MOCK_AGY_MODE")
    if args == ["--version"]:
        print("1.5.30")
        sys.exit(0)
    if args == ["login", "--status"]:
        if mode == "logged_out":
            sys.exit("authentication required")
        print("Logged in")
        sys.exit(0)
    if args == ["models"]:
        print("Fetching available models...")
        if mode == "no_models":
            sys.exit(0)
        print("gemini-4-hydrogen-high   Gemini 4 Hydrogen (High)")
        print("gemini-3.8-flash-medium\\tGemini 3.8 Flash (Medium)")
        sys.exit(0)

    with open(os.environ["MOCK_AGY_LOG"], "a", encoding="utf-8") as log:
        print(json.dumps({"args": args, "prompt": sys.stdin.read(), "cwd": os.getcwd()}), file=log)
    if mode == "malformed":
        print("invalid JSON")
        sys.exit(0)

    print(json.dumps({"event": "init", "conversation_id": "agy-001"}))
    result = {"conversation_id": "agy-001", "status": "SUCCESS", "response": "Gemini reply"}
    if mode == "error":
        result.update(status="ERROR", error="Quota exhausted", response="Partial answer")
    elif mode == "empty":
        result["response"] = " "
    elif mode == "wrong_conversation":
        result["conversation_id"] = "agy-other"
    elif mode == "missing_id":
        del result["conversation_id"]
    print(json.dumps({"event": "result", "result": result}))
    """
)


class TestCliSeat(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.bin_dir = self.tmp / "bin"
        self.bin_dir.mkdir()
        self.claude_bin = _make_executable(self.bin_dir / "claude", MOCK_CLAUDE)
        self.codex_bin = _make_executable(self.bin_dir / "codex", MOCK_CODEX)
        self.agy_bin = _make_executable(self.bin_dir / "agy", MOCK_AGY)
        self.state_dir = self.tmp / "cli_sessions"
        self.workspace = self.tmp / "workspace"
        self.workspace.mkdir()
        self.claude_log = self.tmp / "claude.jsonl"
        self.codex_log = self.tmp / "codex.jsonl"
        self.agy_log = self.tmp / "agy.jsonl"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _base_env(self, **extra: str) -> dict[str, str]:
        env = dict(os.environ)
        env["HOME"] = str(self.tmp)
        env["CLAUDE_BIN"] = str(self.claude_bin)
        env["CODEX_BIN"] = str(self.codex_bin)
        env["AGY_BIN"] = str(self.agy_bin)
        env["MOCK_CLAUDE_LOG"] = str(self.claude_log)
        env["MOCK_CODEX_LOG"] = str(self.codex_log)
        env["MOCK_AGY_LOG"] = str(self.agy_log)
        env.update(extra)
        return env

    def _run_cli(self, cli_args: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CLI_SEAT), *cli_args],
            capture_output=True,
            text=True,
            env=env or self._base_env(),
            check=False,
        )

    def test_probe_available_and_missing(self) -> None:
        proc = self._run_cli(["probe"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["claude"]["available"])
        self.assertEqual(data["claude"]["version"], "claude 2.1.0-mock")
        self.assertTrue(data["codex"]["available"])
        self.assertEqual(data["codex"]["version"], "codex-cli 0.99.0-mock")
        self.assertTrue(data["agy"]["available"])
        self.assertEqual(data["agy"]["path"], str(self.agy_bin))
        self.assertEqual(data["agy"]["models"], ["gemini-4-hydrogen-high", "gemini-3.8-flash-medium"])

        env = self._base_env(CLAUDE_BIN=str(self.tmp / "missing-claude"))
        proc2 = self._run_cli(["probe"], env=env)
        self.assertEqual(proc2.returncode, 0)
        data2 = json.loads(proc2.stdout)
        self.assertFalse(data2["claude"]["available"])
        self.assertFalse(data2["claude"]["installed"])
        self.assertTrue(data2["codex"]["available"])
        self.assertTrue(data2["codex"]["authenticated"])

    def test_probe_filters_the_host_cli_unless_requested(self) -> None:
        for host, hidden in (("codex", "codex"), ("antigravity", "agy")):
            for include in (False, True):
                with self.subTest(host=host, include=include):
                    args = ["probe", "--host", host]
                    if include:
                        args.append("--include-host-cli")
                    proc = self._run_cli(args)
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    expected = {"agy", "claude", "codex"}
                    if not include:
                        expected.remove(hidden)
                    self.assertEqual(set(json.loads(proc.stdout)), expected)

    def test_agy_login_with_no_models_does_not_offer_a_seat(self) -> None:
        proc = self._run_cli(["probe", "--host", "codex"], env=self._base_env(MOCK_AGY_MODE="no_models"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        agy = json.loads(proc.stdout)["agy"]
        self.assertTrue(agy["authenticated"])
        self.assertFalse(agy["available"])
        self.assertEqual(agy["models"], [])

    def test_probe_fallback_paths_and_auth_status(self) -> None:
        fake_home = self.tmp / "fake_home"
        local_bin = fake_home / ".local" / "bin"
        local_bin.mkdir(parents=True)
        remote_dir = fake_home / ".claude" / "remote" / "ccd-cli"
        remote_dir.mkdir(parents=True)
        agy_dir = fake_home / ".gemini" / "bin"
        agy_dir.mkdir(parents=True)

        codex_fallback = _make_executable(local_bin / "codex", MOCK_CODEX)
        claude_remote = _make_executable(remote_dir / "2.1.331-mock", MOCK_CLAUDE)
        agy_fallback = _make_executable(agy_dir / "agy", MOCK_AGY)

        # Give the mock scripts access to Python only. Omit executable overrides.
        (fake_home / "python3").symlink_to(sys.executable)
        env = {
            "HOME": str(fake_home),
            "PATH": str(fake_home),
            "MOCK_CLAUDE_AUTH": "logged_out",
            "MOCK_CODEX_AUTH": "logged_in",
            "MOCK_AGY_MODE": "logged_out",
        }
        proc = self._run_cli(["probe"], env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)

        self.assertEqual(data["codex"]["path"], str(codex_fallback))
        self.assertEqual(data["codex"]["source"], "fallback")
        self.assertTrue(data["codex"]["installed"])
        self.assertTrue(data["codex"]["authenticated"])
        self.assertTrue(data["codex"]["available"])

        self.assertEqual(data["agy"]["path"], str(agy_fallback))
        self.assertTrue(data["agy"]["installed"])
        self.assertFalse(data["agy"]["available"])
        self.assertFalse(data["agy"]["authenticated"])
        self.assertIn("authentication required", data["agy"]["auth_detail"])

        self.assertEqual(data["claude"]["path"], str(claude_remote))
        self.assertEqual(data["claude"]["source"], "claude-remote")
        self.assertTrue(data["claude"]["installed"])
        self.assertFalse(data["claude"]["authenticated"])
        self.assertFalse(data["claude"]["available"])
        self.assertIn("Claude Desktop remote binary found", data["claude"]["auth_detail"])

        # Setting ANTHROPIC_API_KEY makes the remote binary immediately available for headless use.
        env["ANTHROPIC_API_KEY"] = "sk-ant-test"
        proc2 = self._run_cli(["probe"], env=env)
        self.assertEqual(proc2.returncode, 0)
        data2 = json.loads(proc2.stdout)
        self.assertTrue(data2["claude"]["authenticated"])
        self.assertTrue(data2["claude"]["available"])

    def test_claude_fresh_then_resume_persists_session_and_reapplies_flags(self) -> None:
        p1 = self.tmp / "q1_r0.md"
        p1.write_text("Evaluate event sourcing vs outbox.", encoding="utf-8")
        out1 = self.tmp / "r0_claude-cli.md"

        env = self._base_env(CLAUDECODE="1")
        proc1 = self._run_cli(
            [
                "run",
                "--backend", "claude",
                "--seat", "claude-cli",
                "--prompt-file", str(p1),
                "--output", str(out1),
                "--state-dir", str(self.state_dir),
                "--cwd", str(self.workspace),
                "--model", "opus",
                "--effort", "high",
            ],
            env=env,
        )
        self.assertEqual(proc1.returncode, 0, proc1.stdout + proc1.stderr)
        res1 = json.loads(proc1.stdout)
        self.assertEqual(res1["status"], "ok")
        self.assertFalse(res1["resumed"])
        self.assertEqual(res1["session_id"], "claude-sess-001")
        self.assertEqual(res1["turns"], 1)
        self.assertIn("resumed=False", out1.read_text(encoding="utf-8"))

        # Turn 2 (Debate Round 1): omit --model and --effort; runner must reuse stored values & --resume.
        p2 = self.tmp / "q1_d1.md"
        p2.write_text("Debate round 1 briefing.", encoding="utf-8")
        out2 = self.tmp / "d1_claude-cli.md"

        proc2 = self._run_cli(
            [
                "run",
                "--backend", "claude",
                "--seat", "claude-cli",
                "--prompt-file", str(p2),
                "--output", str(out2),
                "--state-dir", str(self.state_dir),
                "--cwd", str(self.workspace),
            ],
            env=env,
        )
        self.assertEqual(proc2.returncode, 0, proc2.stdout + proc2.stderr)
        res2 = json.loads(proc2.stdout)
        self.assertEqual(res2["status"], "ok")
        self.assertTrue(res2["resumed"])
        self.assertEqual(res2["session_id"], "claude-sess-001")
        self.assertEqual(res2["turns"], 2)
        self.assertIn("resumed=True", out2.read_text(encoding="utf-8"))

        logs = [json.loads(line) for line in self.claude_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(logs), 2)
        # CLAUDECODE must be stripped on every invocation.
        self.assertIsNone(logs[0]["claudecode_env"])
        self.assertIsNone(logs[1]["claudecode_env"])
        # Read-only flags + model + effort must be present on BOTH fresh and resumed runs.
        for rec in logs:
            self.assertIn("--permission-mode", rec["args"])
            self.assertIn("dontAsk", rec["args"])
            self.assertIn("--allowedTools", rec["args"])
            self.assertIn("--disallowedTools", rec["args"])
            self.assertIn("--model", rec["args"])
            self.assertIn("opus", rec["args"])
            self.assertIn("--effort", rec["args"])
            self.assertIn("high", rec["args"])
        self.assertNotIn("--resume", logs[0]["args"])
        self.assertIn("--resume", logs[1]["args"])
        self.assertIn("claude-sess-001", logs[1]["args"])

    def test_claude_ephemeral_and_error_handling(self) -> None:
        out = self.tmp / "eph.md"
        proc = self._run_cli(
            [
                "run",
                "--backend", "claude",
                "--seat", "claude-eph",
                "--prompt", "Quick stateless check",
                "--output", str(out),
                "--state-dir", str(self.state_dir),
                "--ephemeral",
            ]
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertFalse((self.state_dir / "claude-eph.json").exists())
        log = json.loads(self.claude_log.read_text(encoding="utf-8").splitlines()[-1])
        self.assertIn("--no-session-persistence", log["args"])

        # Leading warning line before JSON still parses cleanly.
        out_warn = self.tmp / "warn.md"
        proc_warn = self._run_cli(
            [
                "run",
                "--backend", "claude",
                "--seat", "claude-warn",
                "--prompt", "Test warning prelude",
                "--output", str(out_warn),
                "--state-dir", str(self.state_dir),
            ],
            env=self._base_env(MOCK_CLAUDE_MODE="leading_warning"),
        )
        self.assertEqual(proc_warn.returncode, 0, proc_warn.stdout)
        self.assertTrue(out_warn.is_file())

        # is_error=true returns non-zero and does NOT write bogus output file.
        out_err = self.tmp / "err.md"
        proc_err = self._run_cli(
            [
                "run",
                "--backend", "claude",
                "--seat", "claude-err",
                "--prompt", "Trigger error",
                "--output", str(out_err),
                "--state-dir", str(self.state_dir),
            ],
            env=self._base_env(MOCK_CLAUDE_MODE="is_error"),
        )
        self.assertNotEqual(proc_err.returncode, 0)
        self.assertFalse(out_err.exists())
        self.assertIn("Quota exhausted", json.loads(proc_err.stdout)["error"])

    def test_codex_fresh_then_resume_and_jsonl_fallback(self) -> None:
        out1 = self.tmp / "r0_codex-cli.md"
        proc1 = self._run_cli(
            [
                "run",
                "--backend", "codex",
                "--seat", "codex-cli",
                "--prompt", "Inspect architecture.",
                "--output", str(out1),
                "--state-dir", str(self.state_dir),
                "--cwd", str(self.workspace),
                "--model", "gpt-5.4",
                "--effort", "high",
            ]
        )
        self.assertEqual(proc1.returncode, 0, proc1.stdout + proc1.stderr)
        res1 = json.loads(proc1.stdout)
        self.assertEqual(res1["status"], "ok")
        self.assertFalse(res1["resumed"])
        self.assertEqual(res1["session_id"], "codex-thread-001")
        self.assertIn("resumed=False", out1.read_text(encoding="utf-8"))

        # Turn 2: resume + simulate `-o` file not written so JSONL fallback is exercised.
        out2 = self.tmp / "d1_codex-cli.md"
        proc2 = self._run_cli(
            [
                "run",
                "--backend", "codex",
                "--seat", "codex-cli",
                "--prompt", "Respond to peer positions.",
                "--output", str(out2),
                "--state-dir", str(self.state_dir),
                "--cwd", str(self.workspace),
            ],
            env=self._base_env(MOCK_CODEX_MODE="skip_o_file"),
        )
        self.assertEqual(proc2.returncode, 0, proc2.stdout + proc2.stderr)
        res2 = json.loads(proc2.stdout)
        self.assertEqual(res2["status"], "ok")
        self.assertTrue(res2["resumed"])
        self.assertEqual(res2["session_id"], "codex-thread-001")
        self.assertEqual(res2["turns"], 2)
        self.assertIn("resumed=True", out2.read_text(encoding="utf-8"))

        logs = [json.loads(line) for line in self.codex_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(logs), 2)
        # Fresh run uses --sandbox read-only and ends with '-'
        self.assertIn("--sandbox", logs[0]["args"])
        self.assertEqual(logs[0]["args"][-1], "-")
        # Resumed run uses -c sandbox_mode="read-only" (not --sandbox!) and puts flags BEFORE `resume`
        self.assertNotIn("--sandbox", logs[1]["args"])
        self.assertIn('sandbox_mode="read-only"', logs[1]["args"])
        resume_idx = logs[1]["args"].index("resume")
        json_idx = logs[1]["args"].index("--json")
        self.assertLess(json_idx, resume_idx)
        self.assertEqual(logs[1]["args"][resume_idx : resume_idx + 3], ["resume", "codex-thread-001", "-"])

    def test_agy_resumes_the_selected_conversation_with_read_only_settings(self) -> None:
        config = self.tmp / ".gemini" / "antigravity-cli" / "settings.json"
        config.parent.mkdir(parents=True)
        rules = {"deny": ["read_file(*.key)"], "ask": ["read_file(*.env)"]}
        original = json.dumps({"permissions": rules})
        config.write_text(original, encoding="utf-8")
        for turn in (1, 2):
            output = self.tmp / f"answer-{turn}.md"
            prompt = f"Question {turn}\nReview the change."
            args = [
                "run", "--backend", "agy", "--seat", "gemini",
                "--prompt", prompt, "--output", str(output),
                "--state-dir", str(self.state_dir), "--cwd", str(self.workspace),
            ]
            if turn == 1:
                args.extend(["--model", "gemini-4-hydrogen-high", "--effort", "high"])
            proc = self._run_cli(args)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            result = json.loads(proc.stdout)
            self.assertEqual(result["session_id"], "agy-001")
            self.assertEqual(result["resumed"], turn == 2)
            self.assertEqual(result["turns"], turn)
            self.assertEqual(output.read_text(encoding="utf-8").strip(), "Gemini reply")

            call = json.loads(self.agy_log.read_text(encoding="utf-8").splitlines()[-1])
            self.assertEqual(len(call["prompt"].splitlines()), 1)
            message = json.loads(call["prompt"])
            self.assertEqual(message["event"], "user")
            self.assertEqual(message["message"]["content"].strip(), prompt)
            argv = call["args"]
            self.assertNotIn("-p", argv)
            self.assertNotIn(prompt, argv)
            self.assertNotIn("--dangerously-skip-permissions", argv)
            self.assertNotIn("--continue", argv)
            self.assertIn("--disable-slash-commands", argv)
            self.assertEqual(argv[argv.index("--model") + 1], "gemini-4-hydrogen-high")
            self.assertEqual(argv[argv.index("--effort") + 1], "high")
            for flag in ("--input-format", "--output-format"):
                self.assertEqual(argv[argv.index(flag) + 1], "stream-json")
            permissions = json.loads(argv[argv.index("--settings") + 1])["permissions"]
            denied = {"write_file(*)", "command(*)", "mcp(*)", "execute_url(*)", *rules["deny"]}
            self.assertTrue(denied.issubset(permissions["deny"]))
            self.assertIn(rules["ask"][0], permissions["ask"])
            self.assertEqual(config.read_text(encoding="utf-8"), original)
            if turn == 1:
                self.assertNotIn("--conversation", argv)
            else:
                self.assertEqual(argv[argv.index("--conversation") + 1], "agy-001")

    def test_agy_rejects_invalid_results_without_saving_output_or_state(self) -> None:
        for mode in ("error", "malformed", "empty", "missing_id"):
            with self.subTest(mode=mode):
                output = self.tmp / f"{mode}.md"
                proc = self._run_cli(
                    [
                        "run", "--backend", "agy", "--seat", "gemini", "--prompt", "Review.",
                        "--state-dir", str(self.state_dir), "--output", str(output),
                    ],
                    env=self._base_env(MOCK_AGY_MODE=mode),
                )
                self.assertNotEqual(proc.returncode, 0)
                result = json.loads(proc.stdout)
                self.assertEqual(result["status"], "error")
                if mode == "error":
                    self.assertIn("Quota exhausted", result["error"])
                self.assertFalse(output.exists())
                self.assertFalse((self.state_dir / "gemini.json").exists())

    def test_batch_isolates_an_agy_conversation_mismatch(self) -> None:
        manifest = {
            "cwd": str(self.workspace),
            "state_dir": str(self.state_dir),
            "prompt": "Review the design.",
            "seats": [
                {"seat": "gemini", "backend": "agy", "output": str(self.tmp / "gemini.md")},
                {"seat": "claude", "backend": "claude", "output": str(self.tmp / "claude.md")},
            ],
        }
        path = self.tmp / "batch.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        args = ["run-batch", "--manifest", str(path)]
        first = self._run_cli(args)
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        session = self.state_dir / "gemini.json"
        original = session.read_bytes()

        manifest["prompt"] = "Check the disputed claims."
        for seat in manifest["seats"]:
            seat["output"] = str(self.tmp / f"d1_{seat['seat']}.md")
        path.write_text(json.dumps(manifest), encoding="utf-8")
        second = self._run_cli(args, env=self._base_env(MOCK_AGY_MODE="wrong_conversation"))
        self.assertEqual(second.returncode, 1)
        gemini, claude = json.loads(second.stdout)["results"]
        self.assertEqual(gemini["status"], "error")
        self.assertIn("conversation", gemini["error"])
        self.assertEqual(session.read_bytes(), original)
        self.assertFalse((self.tmp / "d1_gemini.md").exists())
        self.assertEqual(claude["status"], "ok")
        self.assertTrue(claude["resumed"])
        self.assertTrue((self.tmp / "d1_claude.md").is_file())

    def test_shared_batch_template_resumes_each_seat_on_follow_up(self) -> None:
        templates = CLI_SEAT.parents[1] / "references" / "templates.md"
        example = templates.read_text(encoding="utf-8").split("```json\n", 1)[1].split("```", 1)[0]
        scratch = self.tmp / "committee files"
        for number in (1, 2):
            question_dir = scratch / f"q{number}"
            question_dir.mkdir(parents=True)
            question = f"Question {number}"
            (question_dir / "question.md").write_text(question, encoding="utf-8")
            manifest = json.loads(
                example.replace("<WORKSPACE>", self.workspace.as_posix())
                .replace("<SCRATCH>", scratch.as_posix())
                .replace("<N>", str(number))
            )
            for entry in manifest["seats"]:
                entry["prompt_prefix"] = f"Answer independently as {entry['seat']}."
            path = question_dir / "cli_batch_r0.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            proc = self._run_cli(["run-batch", "--manifest", str(path)])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            results = json.loads(proc.stdout)["results"]
            self.assertCountEqual([r["backend"] for r in results], ["claude", "codex"])
            for result in results:
                seat = result["seat"]
                self.assertEqual(result["resumed"], number == 2)
                self.assertEqual(result["turns"], number)
                self.assertTrue((question_dir / f"r0_{seat}.md").is_file())
                self.assertTrue((scratch / "cli_sessions" / f"{seat}.json").is_file())
            for log in (self.claude_log, self.codex_log):
                call = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
                self.assertEqual(Path(call["cwd"]), self.workspace)
                self.assertIn(question, call["prompt"])
                self.assertNotIn(str(scratch), call["prompt"])

    def test_run_batch_parallel_and_partial_failure_isolation(self) -> None:
        shared_prompt = self.tmp / "question.md"
        shared_prompt.write_text("# Question Q1\nCompare approach A vs B.\n", encoding="utf-8")

        out_claude = self.tmp / "r0_claude-cli.md"
        out_codex = self.tmp / "r0_codex-cli.md"
        manifest = {
            "cwd": str(self.workspace),
            "state_dir": str(self.state_dir),
            "prompt_file": str(shared_prompt),
            "seats": [
                {
                    "seat": "claude-cli",
                    "backend": "claude",
                    "prompt_prefix": "You are seat claude-cli.",
                    "output": str(out_claude),
                },
                {
                    "seat": "codex-cli",
                    "backend": "codex",
                    "prompt_prefix": "You are seat codex-cli.",
                    "output": str(out_codex),
                },
            ],
        }
        manifest_path = self.tmp / "batch.json"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

        # Verify concurrent execution: two 0.4s seats should complete well under 0.8s.
        t0 = time.monotonic()
        proc = self._run_cli(
            ["run-batch", "--manifest", str(manifest_path)],
            env=self._base_env(MOCK_CLAUDE_DELAY="0.35", MOCK_CODEX_DELAY="0.35"),
        )
        elapsed = time.monotonic() - t0
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertLess(elapsed, 0.65, f"Expected parallel execution, took {elapsed:.2f}s")
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual([r["seat"] for r in payload["results"]], ["claude-cli", "codex-cli"])
        self.assertTrue(out_claude.is_file())
        self.assertTrue(out_codex.is_file())

        # Partial failure: codex fails, claude still succeeds and saves output.
        out_claude2 = self.tmp / "d1_claude-cli.md"
        out_codex2 = self.tmp / "d1_codex-cli.md"
        manifest["seats"][0]["output"] = str(out_claude2)
        manifest["seats"][1]["output"] = str(out_codex2)
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

        proc_fail = self._run_cli(
            ["run-batch", "--manifest", str(manifest_path)],
            env=self._base_env(MOCK_CODEX_MODE="turn_failed"),
        )
        self.assertEqual(proc_fail.returncode, 1)
        payload_fail = json.loads(proc_fail.stdout)
        self.assertFalse(payload_fail["ok"])
        self.assertEqual(payload_fail["results"][0]["status"], "ok")
        self.assertTrue(payload_fail["results"][0]["resumed"])
        self.assertEqual(payload_fail["results"][1]["status"], "error")
        self.assertIn("Rate limit exceeded", payload_fail["results"][1]["error"])
        self.assertTrue(out_claude2.is_file())
        self.assertFalse(out_codex2.exists())

    def test_status_and_reset(self) -> None:
        out = self.tmp / "r0.md"
        self._run_cli(
            [
                "run",
                "--backend", "claude",
                "--seat", "claude-cli",
                "--prompt", "Hi",
                "--output", str(out),
                "--state-dir", str(self.state_dir),
            ]
        )
        st = self._run_cli(["status", "--state-dir", str(self.state_dir)])
        self.assertEqual(st.returncode, 0)
        seats = json.loads(st.stdout)["seats"]
        self.assertEqual(len(seats), 1)
        self.assertEqual(seats[0]["seat"], "claude-cli")

        rst = self._run_cli(["reset", "--state-dir", str(self.state_dir), "--seat", "claude-cli"])
        self.assertEqual(rst.returncode, 0)
        self.assertEqual(json.loads(rst.stdout)["removed"], ["claude-cli"])

        st2 = self._run_cli(["status", "--state-dir", str(self.state_dir)])
        self.assertEqual(json.loads(st2.stdout)["seats"], [])


if __name__ == "__main__":
    unittest.main()
