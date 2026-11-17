"""Workspace-scoped tools exposed to the model."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

WORKSPACE = Path(os.environ.get("AGENT_WORKSPACE", "/workspace")).resolve()
MAX_OUTPUT = 20_000
MAX_COMMAND_TIMEOUT = 600

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "name": "list_files",
        "description": "List files and directories under a workspace-relative path.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Workspace-relative path; use '.' for the root."}},
            "required": ["path"],
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "read_file",
        "description": "Read a UTF-8 text file inside the project workspace.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Workspace-relative file path."}},
            "required": ["path"],
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "write_file",
        "description": "Create or replace a UTF-8 text file inside the project workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Workspace-relative file path."},
                "content": {"type": "string", "description": "Complete file contents."},
            },
            "required": ["path", "content"],
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "run_command",
        "description": "Run a shell command in the project workspace. Use for builds, tests, and project inspection. Commands run as an unprivileged user in the isolated container; the OpenAI API key is not passed to the command.",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Shell command to run."},
                "timeout_seconds": {"type": "integer", "description": "Timeout from 1 to 600 seconds; defaults to 120."},
            },
            "required": ["command"],
            "additionalProperties": False,
        },
    },
]


def _resolve(relative: str) -> Path:
    candidate = (WORKSPACE / relative).resolve()
    if candidate != WORKSPACE and WORKSPACE not in candidate.parents:
        raise ValueError("Path escapes the project workspace.")
    return candidate


def _trim(text: str) -> str:
    if len(text) <= MAX_OUTPUT:
        return text
    return text[:MAX_OUTPUT] + "\n[Output truncated]"


def call_tool(name: str, arguments_json: str) -> str:
    try:
        args = json.loads(arguments_json)
        if not isinstance(args, dict):
            raise ValueError("Tool arguments must be a JSON object.")
        if name == "list_files":
            path = _resolve(args["path"])
            if not path.is_dir():
                raise ValueError(f"Not a directory: {args['path']}")
            entries = sorted(path.iterdir(), key=lambda item: (item.is_file(), item.name.lower()))
            return "\n".join(("[dir] " if item.is_dir() else "[file] ") + item.name for item in entries[:500]) or "(empty directory)"
        if name == "read_file":
            path = _resolve(args["path"])
            if not path.is_file():
                raise ValueError(f"Not a file: {args['path']}")
            with path.open("r", encoding="utf-8", errors="replace") as file:
                return file.read(MAX_OUTPUT + 1) + ("\n[Output truncated]" if path.stat().st_size > MAX_OUTPUT else "")
        if name == "write_file":
            path = _resolve(args["path"])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.parent.chmod(0o777)
            path.write_text(args["content"], encoding="utf-8")
            path.chmod(0o666)
            return f"Wrote {args['path']} ({len(args['content'])} characters)."
        if name == "run_command":
            command = args.get("command")
            if not isinstance(command, str) or not command.strip():
                raise ValueError("command must be a non-empty string")
            timeout = max(1, min(int(args.get("timeout_seconds", 120)), MAX_COMMAND_TIMEOUT))
            # The agent process owns the API key. Project commands run as nobody and
            # receive a small environment allowlist, so they cannot read the key.
            env = {
                "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
                "HOME": "/tmp",
                "LANG": "C.UTF-8",
                "JAVA_HOME": os.environ.get("JAVA_HOME", "/opt/java/openjdk"),
                "SPRING_DATASOURCE_URL": os.environ.get("SPRING_DATASOURCE_URL", "jdbc:postgresql://postgres:5432/todo"),
                "SPRING_DATASOURCE_USERNAME": os.environ.get("SPRING_DATASOURCE_USERNAME", "todo"),
                "SPRING_DATASOURCE_PASSWORD": os.environ.get("SPRING_DATASOURCE_PASSWORD", "todo"),
                "PGHOST": "postgres",
                "PGDATABASE": "todo",
                "PGUSER": "todo",
                "PGPASSWORD": os.environ.get("SPRING_DATASOURCE_PASSWORD", "todo"),
                "GIT_CONFIG_COUNT": "1",
                "GIT_CONFIG_KEY_0": "safe.directory",
                "GIT_CONFIG_VALUE_0": "/workspace",
            }
            result = subprocess.run(
                ["setpriv", "--reuid=65534", "--regid=65534", "--clear-groups", "/bin/bash", "-lc", command],
                cwd=WORKSPACE,
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=timeout,
                check=False,
            )
            return _trim(f"exit_code={result.returncode}\n{result.stdout}")
        raise ValueError(f"Unknown tool: {name}")
    except subprocess.TimeoutExpired as exc:
        return _trim(f"Command timed out after {exc.timeout} seconds.\n{exc.stdout or ''}")
    except Exception as exc:
        return f"Tool error: {type(exc).__name__}: {exc}"
