#!/usr/bin/env python3
"""Headless CLI seat runner for the Model Committee skill.

Runs Claude Code, Codex CLI, and Antigravity CLI in
non-interactive, read-only mode while preserving per-seat session history
across debate rounds (R0 -> D1..D3) and follow-up questions (Q2, Q3, ...).

Uses only the Python 3 standard library.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any

DEFAULT_CLAUDE_ALLOWED_TOOLS = ("Read", "Glob", "Grep", "WebSearch", "WebFetch")
DEFAULT_CLAUDE_DISALLOWED_TOOLS = ("Edit", "Write", "NotebookEdit")
DEFAULT_TIMEOUT_SEC = 600
CLI_BACKENDS = ("claude", "codex", "agy")
HOST_CLI = {"codex": "codex", "antigravity": "agy"}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _is_executable_file(path: Path) -> bool:
    try:
        return path.is_file() and os.access(path, os.X_OK)
    except OSError:
        return False


def _fallback_candidate_paths(backend: str, home: Path) -> list[tuple[Path, str]]:
    """Return ordered (candidate_path, source_label) pairs for non-login shells."""
    candidates: list[tuple[Path, str]] = []
    if backend == "codex":
        candidates.extend(
            [
                (home / ".local" / "bin" / "codex", "fallback"),
                (home / ".codex" / "packages" / "standalone" / "current" / "bin" / "codex", "fallback"),
            ]
        )
    elif backend == "claude":
        candidates.extend(
            [
                (home / ".local" / "bin" / "claude", "fallback"),
                (home / ".claude" / "local" / "claude", "fallback"),
                (home / ".claude" / "local" / "node_modules" / ".bin" / "claude", "fallback"),
            ]
        )
    elif backend == "agy":
        candidates.extend(
            [
                (home / ".gemini" / "bin" / "agy", "fallback"),
                (home / ".local" / "bin" / "agy", "fallback"),
            ]
        )

    common_dirs = [
        home / ".npm-global" / "bin",
        home / ".volta" / "bin",
        home / ".bun" / "bin",
        home / ".cargo" / "bin",
        home / ".local" / "share" / "fnm" / "aliases" / "default" / "bin",
        home / "bin",
        Path("/opt/homebrew/bin"),
        Path("/usr/local/bin"),
    ]
    for directory in common_dirs:
        candidates.append((directory / backend, "fallback"))

    nvm_dir = home / ".nvm" / "versions" / "node"
    if nvm_dir.is_dir():
        try:
            node_dirs = sorted(nvm_dir.iterdir(), key=lambda p: p.name, reverse=True)
            for node_dir in node_dirs:
                candidates.append((node_dir / "bin" / backend, "fallback"))
        except OSError:
            pass

    if backend == "claude":
        remote_dir = home / ".claude" / "remote" / "ccd-cli"
        if remote_dir.is_dir():
            try:
                remote_bins = sorted(
                    (p for p in remote_dir.iterdir() if _is_executable_file(p)),
                    key=lambda p: (p.stat().st_mtime, p.name),
                    reverse=True,
                )
                for remote_bin in remote_bins:
                    candidates.append((remote_bin, "claude-remote"))
            except OSError:
                pass

    return candidates


def _resolve_binary_with_source(backend: str) -> tuple[str | None, str | None]:
    if backend not in CLI_BACKENDS:
        raise ValueError(f"Unsupported backend: {backend!r}")

    env_var = f"{backend.upper()}_BIN"
    override = os.environ.get(env_var)
    if override:
        return override, "env"

    found_on_path = shutil.which(backend)
    if found_on_path:
        return found_on_path, "path"

    home = Path(os.environ.get("HOME") or Path.home())
    for candidate, source in _fallback_candidate_paths(backend, home):
        if _is_executable_file(candidate):
            return str(candidate), source

    return None, None


def _resolve_binary(backend: str) -> str | None:
    path, _source = _resolve_binary_with_source(backend)
    return path


def _extract_first_json_object(raw: str) -> dict[str, Any] | None:
    start = raw.find("{")
    if start == -1:
        return None
    decoder = json.JSONDecoder()
    try:
        obj, _end = decoder.raw_decode(raw, start)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        return None


def _probe_auth(backend: str, binary: str, source: str | None) -> tuple[bool | None, str | None]:
    env = dict(os.environ)
    if backend == "claude":
        env.pop("CLAUDECODE", None)
        if env.get("ANTHROPIC_API_KEY") or env.get("CLAUDE_CODE_OAUTH_TOKEN"):
            return True, "Authenticated via environment variable"
        try:
            proc = subprocess.run(
                [binary, "auth", "status"],
                capture_output=True,
                text=True,
                timeout=10,
                env=env,
                check=False,
            )
            combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
            parsed = _extract_first_json_object(combined)
            if parsed is not None and "loggedIn" in parsed:
                logged_in = bool(parsed.get("loggedIn"))
                method = parsed.get("authMethod") or "unknown"
                if logged_in:
                    return True, f"Logged in ({method})"
                if source == "claude-remote":
                    return (
                        False,
                        "Claude Desktop remote binary found, but not logged in locally on this host; "
                        f"run `{binary} auth login` (or `{binary} setup-token` / set ANTHROPIC_API_KEY)",
                    )
                return False, f"Not logged in on this host; run `{binary} auth login` or set ANTHROPIC_API_KEY"
        except (OSError, subprocess.TimeoutExpired):
            return None, None
        return None, None

    # backend == "codex"
    try:
        proc = subprocess.run(
            [binary, "login", "status"],
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
            check=False,
        )
        raw = (proc.stdout or proc.stderr or "").strip()
        first_line = raw.splitlines()[0].strip() if raw else ""
        lower = raw.lower()
        if proc.returncode == 0 and "logged in" in lower and "not logged in" not in lower:
            return True, first_line or "Logged in"
        if env.get("OPENAI_API_KEY"):
            return True, "Authenticated via OPENAI_API_KEY"
        if "not logged in" in lower or proc.returncode != 0:
            return False, first_line or "Not logged in; run `codex login` or set OPENAI_API_KEY"
    except (OSError, subprocess.TimeoutExpired):
        if env.get("OPENAI_API_KEY"):
            return True, "Authenticated via OPENAI_API_KEY"
        return None, None
    return None, None


def _probe_agy(binary: str) -> dict[str, Any]:
    """Check login without printing the account name. Only advertise usable model IDs."""
    result: dict[str, Any] = {"available": False, "models": [], "authenticated": None, "auth_detail": None}
    try:
        login = subprocess.run(
            [binary, "login", "--status"], stdin=subprocess.DEVNULL,
            capture_output=True, text=True, timeout=15,
        )
        if login.returncode:
            result["authenticated"] = False if login.returncode == 1 else None
            result["auth_detail"] = "AGY login check failed. Check host permissions and run `agy login --status`."
            if "authentication required" in (login.stdout + login.stderr).lower():
                result["auth_detail"] = "AGY authentication required. Run `agy login`."
            return result
        result["authenticated"] = True
        listing = subprocess.run(
            [binary, "models"], stdin=subprocess.DEVNULL,
            capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        result["auth_detail"] = f"AGY discovery failed: {exc}"
        return result

    # Each row starts with the model ID, then whitespace and the display name.
    models = []
    for line in listing.stdout.splitlines():
        row = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9_./:-]*)(?:\t| {2,})\S.*", line.strip())
        if row:
            models.append(row[1])
    if listing.returncode or not models:
        result["auth_detail"] = "Could not list AGY models. Check `agy models` and host permissions."
        return result
    result.update(available=True, models=models)
    return result


def _probe_binary(backend: str) -> dict[str, Any]:
    binary, source = _resolve_binary_with_source(backend)
    if not binary or not _is_executable_file(Path(binary)):
        return {
            "available": False,
            "installed": False,
            "authenticated": None,
            "auth_detail": None,
            "source": source,
            "path": binary,
            "version": None,
        }

    version = None
    try:
        env = dict(os.environ)
        if backend == "claude":
            env.pop("CLAUDECODE", None)
        proc = subprocess.run(
            [binary, "--version"],
            capture_output=True,
            text=True,
            timeout=15,
            env=env,
            check=False,
        )
        raw = (proc.stdout or proc.stderr or "").strip()
        if raw:
            version = raw.splitlines()[0].strip()
    except (OSError, subprocess.TimeoutExpired):
        version = None

    report: dict[str, Any] = {
        "installed": True,
        "source": source,
        "path": binary,
        "version": version,
    }
    if backend == "agy":
        report.update(_probe_agy(binary))
    else:
        authenticated, auth_detail = _probe_auth(backend, binary, source)
        report.update(available=authenticated is not False, authenticated=authenticated, auth_detail=auth_detail)
    return report


def _state_path(state_dir: Path, seat: str) -> Path:
    safe_seat = seat.replace("/", "_").replace("\\", "_")
    return state_dir / f"{safe_seat}.json"


def _load_state(state_dir: Path, seat: str) -> dict[str, Any] | None:
    path = _state_path(state_dir, seat)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _save_state(state_dir: Path, seat: str, payload: dict[str, Any]) -> None:
    _atomic_write_text(_state_path(state_dir, seat), json.dumps(payload, indent=2) + "\n")


def _parse_claude_json(stdout: str) -> dict[str, Any]:
    text = stdout.strip()
    if not text:
        raise ValueError("Claude CLI produced empty stdout")
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Fallback: scan lines from the end in case warnings preceded JSON output.
    for line in reversed(text.splitlines()):
        candidate = line.strip()
        if not candidate or not candidate.startswith("{"):
            continue
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            continue

    raise ValueError(f"Could not parse JSON from Claude CLI stdout: {text[:300]!r}")


def _parse_codex_jsonl(stdout: str) -> tuple[str | None, list[str], list[str]]:
    """Extract (thread_id, agent_messages, errors) from `codex exec --json` JSONL."""
    thread_id: str | None = None
    messages: list[str] = []
    errors: list[str] = []

    for raw_line in stdout.splitlines():
        line = raw_line.strip()
        if not line or not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue

        ev_type = event.get("type")
        if ev_type == "thread.started":
            tid = event.get("thread_id") or event.get("session_id")
            if isinstance(tid, str) and tid:
                thread_id = tid
        elif ev_type == "item.completed":
            item = event.get("item")
            if isinstance(item, dict) and item.get("type") in ("agent_message", "assistant_message"):
                text = item.get("text")
                if isinstance(text, str) and text.strip():
                    messages.append(text)
        elif ev_type in ("error", "turn.failed"):
            err = event.get("error")
            if isinstance(err, dict):
                msg = err.get("message") or json.dumps(err)
            elif isinstance(err, str):
                msg = err
            else:
                msg = event.get("message") or json.dumps(event)
            errors.append(str(msg))

    return thread_id, messages, errors


def _build_claude_cmd(
    binary: str,
    *,
    session_id: str | None,
    model: str | None,
    effort: str | None,
    read_only: bool,
    ephemeral: bool,
    permission_mode: str | None,
    allowed_tools: list[str] | None,
    disallowed_tools: list[str] | None,
    extra_args: list[str] | None,
) -> list[str]:
    cmd = [binary, "-p", "--output-format", "json"]

    if session_id and not ephemeral:
        cmd.extend(["--resume", session_id])
    if ephemeral:
        cmd.append("--no-session-persistence")
    if model:
        cmd.extend(["--model", model])
    if effort:
        cmd.extend(["--effort", effort])

    if read_only:
        mode = permission_mode or "dontAsk"
        cmd.extend(["--permission-mode", mode])
        allow = allowed_tools if allowed_tools is not None else list(DEFAULT_CLAUDE_ALLOWED_TOOLS)
        if allow:
            cmd.extend(["--allowedTools", ",".join(allow)])
        disallow = (
            disallowed_tools if disallowed_tools is not None else list(DEFAULT_CLAUDE_DISALLOWED_TOOLS)
        )
        if disallow:
            cmd.extend(["--disallowedTools", ",".join(disallow)])
    else:
        if permission_mode:
            cmd.extend(["--permission-mode", permission_mode])
        if allowed_tools:
            cmd.extend(["--allowedTools", ",".join(allowed_tools)])
        if disallowed_tools:
            cmd.extend(["--disallowedTools", ",".join(disallowed_tools)])

    if extra_args:
        cmd.extend(extra_args)

    return cmd


def _build_codex_cmd(
    binary: str,
    *,
    session_id: str | None,
    last_message_file: Path,
    model: str | None,
    effort: str | None,
    read_only: bool,
    ephemeral: bool,
    extra_args: list[str] | None,
) -> list[str]:
    cmd = [binary, "exec"]
    is_resume = bool(session_id) and not ephemeral

    if read_only:
        if is_resume:
            # Several Codex CLI versions reject `--sandbox` on `exec resume`;
            # `-c sandbox_mode="read-only"` works uniformly across versions.
            cmd.extend(["-c", 'sandbox_mode="read-only"'])
        else:
            cmd.extend(["--sandbox", "read-only"])

    cmd.extend(["--skip-git-repo-check", "--json", "-o", str(last_message_file)])

    if ephemeral and not is_resume:
        cmd.append("--ephemeral")
    if model:
        cmd.extend(["-m", model])
    if effort:
        cmd.extend(["-c", f"model_reasoning_effort={effort}"])
    if extra_args:
        cmd.extend(extra_args)

    if is_resume:
        assert session_id is not None
        cmd.extend(["resume", session_id, "-"])
    else:
        cmd.append("-")

    return cmd


def _agy_read_only_settings() -> str:
    """Preserve the user's restrictions when AGY replaces the session permission lists."""
    path = Path.home() / ".gemini" / "antigravity-cli" / "settings.json"
    try:
        settings = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        settings = {}
    permissions = settings.get("permissions", {}) if isinstance(settings, dict) else None
    if not isinstance(permissions, dict):
        raise ValueError("Invalid AGY permissions in settings.json")
    deny = permissions.get("deny", [])
    ask = permissions.get("ask", [])
    if not isinstance(deny, list) or not isinstance(ask, list):
        raise ValueError("Invalid AGY deny or ask list in settings.json")
    blocked = ["write_file(*)", "command(*)", "mcp(*)", "execute_url(*)"]
    return json.dumps({"agentMode": "", "permissions": {"deny": deny + blocked, "ask": ask}})


def _build_agy_cmd(
    binary: str,
    *,
    session_id: str | None,
    model: str | None,
    effort: str | None,
) -> list[str]:
    # One user event on stdin keeps the full prompt out of the process arguments.
    cmd = [
        binary, "--input-format", "stream-json", "--output-format", "stream-json",
        "--disable-slash-commands", "--settings", _agy_read_only_settings(),
    ]
    if session_id:
        cmd.extend(["--conversation", session_id])
    if model:
        cmd.extend(["--model", model])
    if effort:
        cmd.extend(["--effort", effort])
    return cmd


def _parse_agy_result(proc: subprocess.CompletedProcess[str]) -> tuple[str, str]:
    """Accept only the terminal result. Ignore intermediate messages and tool events."""
    result = None
    for line in proc.stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and event.get("event") == "result":
            result = event.get("result")
    if not isinstance(result, dict):
        raise ValueError(proc.stderr.strip() or "AGY CLI returned no result event")
    if proc.returncode or result.get("status") != "SUCCESS":
        raise ValueError(result.get("error") or proc.stderr.strip() or f"AGY status: {result.get('status')}")
    response = result.get("response")
    conversation_id = result.get("conversation_id")
    if not isinstance(response, str) or not response.strip():
        raise ValueError("AGY CLI returned an empty response")
    if not isinstance(conversation_id, str) or not conversation_id.strip():
        raise ValueError("AGY CLI returned no conversation ID")
    return conversation_id, response.strip()


@dataclass
class SeatSpec:
    seat: str
    backend: str
    prompt_text: str
    output: Path
    state_dir: Path
    cwd: Path
    model: str | None = None
    effort: str | None = None
    timeout: int = DEFAULT_TIMEOUT_SEC
    new_session: bool = False
    ephemeral: bool = False
    read_only: bool = True
    permission_mode: str | None = None
    allowed_tools: list[str] | None = None
    disallowed_tools: list[str] | None = None
    extra_args: list[str] | None = None


def run_seat(spec: SeatSpec) -> dict[str, Any]:
    started = time.monotonic()

    if spec.backend not in CLI_BACKENDS:
        return {
            "seat": spec.seat,
            "backend": spec.backend,
            "status": "error",
            "error": f"Unsupported backend: {spec.backend!r}. Choose from {', '.join(CLI_BACKENDS)}.",
        }

    binary = _resolve_binary(spec.backend)
    if not binary or not (os.path.isfile(binary) and os.access(binary, os.X_OK)):
        return {
            "seat": spec.seat,
            "backend": spec.backend,
            "status": "error",
            "error": f"CLI binary for {spec.backend!r} not found or not executable",
        }

    prior_state = None if (spec.new_session or spec.ephemeral) else _load_state(spec.state_dir, spec.seat)
    if prior_state and prior_state.get("backend") != spec.backend:
        # Backend changed for the same seat name — start a fresh session cleanly.
        prior_state = None

    prior_session_id = prior_state.get("session_id") if prior_state else None
    effective_model = spec.model or (prior_state.get("model") if prior_state else None)
    effective_effort = spec.effort or (prior_state.get("effort") if prior_state else None)
    prior_turns = int(prior_state.get("turns", 0)) if prior_state else 0

    env = dict(os.environ)
    bin_dir = str(Path(binary).parent)
    current_path = env.get("PATH", "")
    path_parts = current_path.split(os.pathsep) if current_path else []
    if bin_dir and bin_dir not in path_parts:
        env["PATH"] = f"{bin_dir}{os.pathsep}{current_path}" if current_path else bin_dir
    if spec.backend == "claude":
        # Avoid nested-session refusal when launched from an environment with CLAUDECODE set.
        env.pop("CLAUDECODE", None)

    tmp_last_msg: Path | None = None
    prompt = spec.prompt_text
    try:
        if spec.backend == "claude":
            cmd = _build_claude_cmd(
                binary,
                session_id=prior_session_id,
                model=effective_model,
                effort=effective_effort,
                read_only=spec.read_only,
                ephemeral=spec.ephemeral,
                permission_mode=spec.permission_mode,
                allowed_tools=spec.allowed_tools,
                disallowed_tools=spec.disallowed_tools,
                extra_args=spec.extra_args,
            )
        elif spec.backend == "agy":
            if spec.ephemeral:
                raise ValueError("AGY CLI does not support ephemeral sessions")
            if not spec.read_only or spec.extra_args:
                raise ValueError("AGY seats require read-only sessions without extra CLI arguments")
            cmd = _build_agy_cmd(
                binary, session_id=prior_session_id, model=effective_model, effort=effective_effort,
            )
            prompt = json.dumps({"event": "user", "message": {"content": prompt}}) + "\n"
        else:
            fd, tmp_name = tempfile.mkstemp(prefix=f"codex_last_{spec.seat}_", suffix=".md")
            os.close(fd)
            tmp_last_msg = Path(tmp_name)
            cmd = _build_codex_cmd(
                binary,
                session_id=prior_session_id,
                last_message_file=tmp_last_msg,
                model=effective_model,
                effort=effective_effort,
                read_only=spec.read_only,
                ephemeral=spec.ephemeral,
                extra_args=spec.extra_args,
            )

        try:
            proc = subprocess.run(
                cmd,
                input=prompt,
                capture_output=True,
                text=True,
                cwd=str(spec.cwd),
                env=env,
                timeout=spec.timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {
                "seat": spec.seat,
                "backend": spec.backend,
                "status": "error",
                "resumed": bool(prior_session_id),
                "error": f"Timed out after {spec.timeout}s",
                "elapsed_sec": round(time.monotonic() - started, 2),
            }

        elapsed = round(time.monotonic() - started, 2)

        if spec.backend == "claude":
            parsed: dict[str, Any] | None = None
            parse_err: str | None = None
            if proc.stdout.strip():
                try:
                    parsed = _parse_claude_json(proc.stdout)
                except ValueError as exc:
                    parse_err = str(exc)

            if proc.returncode != 0 or (parsed and parsed.get("is_error")):
                err_detail = (
                    (parsed.get("result") if parsed else None)
                    or proc.stderr.strip()
                    or parse_err
                    or f"Exited with code {proc.returncode}"
                )
                return {
                    "seat": spec.seat,
                    "backend": spec.backend,
                    "status": "error",
                    "resumed": bool(prior_session_id),
                    "returncode": proc.returncode,
                    "error": str(err_detail).strip(),
                    "elapsed_sec": elapsed,
                }

            if parsed is None:
                return {
                    "seat": spec.seat,
                    "backend": spec.backend,
                    "status": "error",
                    "resumed": bool(prior_session_id),
                    "error": parse_err or "Claude CLI returned empty output",
                    "elapsed_sec": elapsed,
                }

            result_text = str(parsed.get("result") or "").strip()
            new_session_id = parsed.get("session_id") or prior_session_id
            if not result_text:
                return {
                    "seat": spec.seat,
                    "backend": spec.backend,
                    "status": "error",
                    "resumed": bool(prior_session_id),
                    "error": "Claude CLI returned an empty 'result' field",
                    "elapsed_sec": elapsed,
                }
        elif spec.backend == "agy":
            new_session_id, result_text = _parse_agy_result(proc)
            if prior_session_id and new_session_id != prior_session_id:
                raise ValueError("AGY did not resume the requested conversation")
        else:
            parsed_tid, messages, stream_errors = _parse_codex_jsonl(proc.stdout)
            new_session_id = parsed_tid or prior_session_id

            result_text = ""
            if tmp_last_msg and tmp_last_msg.is_file():
                file_text = tmp_last_msg.read_text(encoding="utf-8", errors="replace").strip()
                if file_text:
                    result_text = file_text
            if not result_text and messages:
                result_text = messages[-1].strip()

            if proc.returncode != 0 or (stream_errors and not result_text):
                err_detail = (
                    "; ".join(stream_errors)
                    or proc.stderr.strip()
                    or f"Exited with code {proc.returncode}"
                )
                return {
                    "seat": spec.seat,
                    "backend": spec.backend,
                    "status": "error",
                    "resumed": bool(prior_session_id),
                    "returncode": proc.returncode,
                    "error": err_detail.strip(),
                    "elapsed_sec": elapsed,
                }

            if not result_text:
                return {
                    "seat": spec.seat,
                    "backend": spec.backend,
                    "status": "error",
                    "resumed": bool(prior_session_id),
                    "error": "Codex CLI produced no assistant message output",
                    "elapsed_sec": elapsed,
                }

        _atomic_write_text(spec.output, result_text + "\n")

        turns = prior_turns + 1
        if not spec.ephemeral and new_session_id:
            _save_state(
                spec.state_dir,
                spec.seat,
                {
                    "seat": spec.seat,
                    "backend": spec.backend,
                    "session_id": new_session_id,
                    "model": effective_model,
                    "effort": effective_effort,
                    "cwd": str(spec.cwd),
                    "turns": turns,
                    "updated_at": _utc_now_iso(),
                },
            )

        return {
            "seat": spec.seat,
            "backend": spec.backend,
            "status": "ok",
            "resumed": bool(prior_session_id),
            "session_id": new_session_id,
            "model": effective_model,
            "effort": effective_effort,
            "output": str(spec.output),
            "turns": turns,
            "elapsed_sec": elapsed,
        }
    except (ValueError, OSError) as exc:
        return {
            "seat": spec.seat,
            "backend": spec.backend,
            "status": "error",
            "resumed": bool(prior_session_id),
            "error": str(exc),
            "elapsed_sec": round(time.monotonic() - started, 2),
        }
    finally:
        if tmp_last_msg is not None:
            try:
                tmp_last_msg.unlink(missing_ok=True)
            except OSError:
                pass


def _compose_prompt(
    *,
    prompt_file: str | None,
    prompt_inline: str | None,
    prompt_prefix: str | None = None,
    prompt_suffix: str | None = None,
) -> str:
    parts: list[str] = []
    if prompt_prefix:
        parts.append(prompt_prefix.rstrip())
    if prompt_file:
        parts.append(Path(prompt_file).read_text(encoding="utf-8").strip())
    elif prompt_inline:
        parts.append(prompt_inline.strip())
    if prompt_suffix:
        parts.append(prompt_suffix.strip())
    composed = "\n\n".join(p for p in parts if p)
    if not composed:
        raise ValueError("Prompt is empty; provide --prompt-file or --prompt")
    return composed + "\n"


def _cmd_probe(args: argparse.Namespace) -> int:
    hidden = None if args.include_host_cli else HOST_CLI.get(args.host)
    report = {backend: _probe_binary(backend) for backend in CLI_BACKENDS if backend != hidden}
    print(json.dumps(report, indent=2))
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    prompt_text = _compose_prompt(
        prompt_file=args.prompt_file,
        prompt_inline=args.prompt,
        prompt_prefix=args.prompt_prefix,
        prompt_suffix=args.prompt_suffix,
    )
    allowed_tools = [t.strip() for t in args.allowed_tools.split(",") if t.strip()] if args.allowed_tools else None
    disallowed_tools = (
        [t.strip() for t in args.disallowed_tools.split(",") if t.strip()] if args.disallowed_tools else None
    )

    spec = SeatSpec(
        seat=args.seat,
        backend=args.backend,
        prompt_text=prompt_text,
        output=Path(args.output),
        state_dir=Path(args.state_dir),
        cwd=Path(args.cwd) if args.cwd else Path.cwd(),
        model=args.model,
        effort=args.effort,
        timeout=args.timeout,
        new_session=args.new_session,
        ephemeral=args.ephemeral,
        read_only=not args.allow_edits,
        permission_mode=args.permission_mode,
        allowed_tools=allowed_tools,
        disallowed_tools=disallowed_tools,
        extra_args=args.extra_arg or None,
    )
    result = run_seat(spec)
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "ok" else 1


def _cmd_run_batch(args: argparse.Namespace) -> int:
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or not isinstance(manifest.get("seats"), list):
        raise ValueError("Batch manifest must be a JSON object with a 'seats' list")

    default_cwd = Path(manifest.get("cwd") or Path.cwd())
    default_state_dir = Path(manifest["state_dir"])
    default_timeout = int(manifest.get("timeout", DEFAULT_TIMEOUT_SEC))
    default_ephemeral = bool(manifest.get("ephemeral", False))
    default_new_session = bool(manifest.get("new_session", False))
    default_read_only = bool(manifest.get("read_only", True))
    shared_prompt_file = manifest.get("prompt_file")
    shared_prompt_inline = manifest.get("prompt")

    specs: list[SeatSpec] = []
    for entry in manifest["seats"]:
        if not isinstance(entry, dict):
            raise ValueError("Each seat entry in 'seats' must be a JSON object")
        prompt_text = _compose_prompt(
            prompt_file=entry.get("prompt_file", shared_prompt_file),
            prompt_inline=entry.get("prompt", shared_prompt_inline),
            prompt_prefix=entry.get("prompt_prefix"),
            prompt_suffix=entry.get("prompt_suffix"),
        )
        specs.append(
            SeatSpec(
                seat=entry["seat"],
                backend=entry["backend"],
                prompt_text=prompt_text,
                output=Path(entry["output"]),
                state_dir=Path(entry.get("state_dir", default_state_dir)),
                cwd=Path(entry.get("cwd", default_cwd)),
                model=entry.get("model"),
                effort=entry.get("effort"),
                timeout=int(entry.get("timeout", default_timeout)),
                new_session=bool(entry.get("new_session", default_new_session)),
                ephemeral=bool(entry.get("ephemeral", default_ephemeral)),
                read_only=bool(entry.get("read_only", default_read_only)),
                permission_mode=entry.get("permission_mode"),
                allowed_tools=entry.get("allowed_tools"),
                disallowed_tools=entry.get("disallowed_tools"),
                extra_args=entry.get("extra_args"),
            )
        )

    if not specs:
        print(json.dumps({"ok": True, "results": []}, indent=2))
        return 0

    max_workers = max(1, min(len(specs), int(manifest.get("max_workers", len(specs)))))
    results_by_index: dict[int, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        future_map = {pool.submit(run_seat, spec): idx for idx, spec in enumerate(specs)}
        for fut in as_completed(future_map):
            idx = future_map[fut]
            try:
                results_by_index[idx] = fut.result()
            except Exception as exc:  # pragma: no cover - defensive guard
                results_by_index[idx] = {
                    "seat": specs[idx].seat,
                    "backend": specs[idx].backend,
                    "status": "error",
                    "error": f"Unhandled exception: {exc}",
                }

    ordered_results = [results_by_index[i] for i in range(len(specs))]
    all_ok = all(r.get("status") == "ok" for r in ordered_results)
    print(json.dumps({"ok": all_ok, "results": ordered_results}, indent=2))
    return 0 if all_ok else 1


def _cmd_status(args: argparse.Namespace) -> int:
    state_dir = Path(args.state_dir)
    seats: list[dict[str, Any]] = []
    if state_dir.is_dir():
        for path in sorted(state_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    seats.append(data)
            except (OSError, json.JSONDecodeError):
                continue
    print(json.dumps({"state_dir": str(state_dir), "seats": seats}, indent=2))
    return 0


def _cmd_reset(args: argparse.Namespace) -> int:
    state_dir = Path(args.state_dir)
    removed: list[str] = []
    if args.all:
        if state_dir.is_dir():
            for path in sorted(state_dir.glob("*.json")):
                path.unlink(missing_ok=True)
                removed.append(path.stem)
    elif args.seat:
        target = _state_path(state_dir, args.seat)
        if target.is_file():
            target.unlink(missing_ok=True)
            removed.append(args.seat)
    else:
        raise ValueError("Provide --seat <name> or --all")

    print(json.dumps({"removed": removed}, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run Claude Code, Codex CLI, and Antigravity CLI seats for Model Committee."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_probe = sub.add_parser("probe", help="Check CLI availability and list AGY model IDs.")
    p_probe.add_argument("--host", choices=HOST_CLI, help="Skip the CLI of this host.")
    p_probe.add_argument("--include-host-cli", action="store_true", help="Also probe the host's CLI.")
    p_probe.set_defaults(func=_cmd_probe)

    p_run = sub.add_parser("run", help="Run one turn for a single headless CLI seat.")
    p_run.add_argument("--backend", required=True, choices=CLI_BACKENDS)
    p_run.add_argument("--seat", required=True, help="Committee seat name (e.g. claude-cli).")
    p_run.add_argument("--prompt-file", help="Path to prompt markdown/text file.")
    p_run.add_argument("--prompt", help="Inline prompt text (alternative to --prompt-file).")
    p_run.add_argument("--prompt-prefix", help="Optional text prepended before prompt.")
    p_run.add_argument("--prompt-suffix", help="Optional text appended after prompt.")
    p_run.add_argument("--output", required=True, help="Output markdown path (e.g. r0_claude-cli.md).")
    p_run.add_argument("--state-dir", required=True, help="Directory for persistent session IDs.")
    p_run.add_argument("--cwd", help="Working directory for the CLI process.")
    p_run.add_argument("--model", help="Optional model ID override for the CLI.")
    p_run.add_argument("--effort", help="Optional reasoning effort level (e.g. low, medium, high, xhigh).")
    p_run.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SEC, help="Timeout in seconds.")
    p_run.add_argument("--new-session", action="store_true", help="Ignore prior saved session and start fresh.")
    p_run.add_argument("--ephemeral", action="store_true", help="Do not persist CLI session history to disk.")
    p_run.add_argument(
        "--allow-edits",
        action="store_true",
        help="Disable default read-only restrictions (only use when designated as single writer).",
    )
    p_run.add_argument("--permission-mode", help="Claude CLI --permission-mode override.")
    p_run.add_argument("--allowed-tools", help="Comma-separated Claude CLI --allowedTools override.")
    p_run.add_argument("--disallowed-tools", help="Comma-separated Claude CLI --disallowedTools override.")
    p_run.add_argument("--extra-arg", action="append", help="Extra CLI argument (repeatable).")
    p_run.set_defaults(func=_cmd_run)

    p_batch = sub.add_parser("run-batch", help="Run multiple headless CLI seats concurrently from a JSON manifest.")
    p_batch.add_argument("--manifest", required=True, help="Path to batch manifest JSON file.")
    p_batch.set_defaults(func=_cmd_run_batch)

    p_status = sub.add_parser("status", help="List persisted CLI seat sessions.")
    p_status.add_argument("--state-dir", required=True, help="Directory holding session JSON files.")
    p_status.set_defaults(func=_cmd_status)

    p_reset = sub.add_parser("reset", help="Clear persisted session state for one or all CLI seats.")
    p_reset.add_argument("--state-dir", required=True, help="Directory holding session JSON files.")
    p_reset.add_argument("--seat", help="Seat name to reset.")
    p_reset.add_argument("--all", action="store_true", help="Reset all saved CLI seats.")
    p_reset.set_defaults(func=_cmd_reset)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:
        print(json.dumps({"status": "error", "error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
