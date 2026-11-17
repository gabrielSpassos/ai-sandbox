"""Host-side CLI for creating and managing isolated agent tasks."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PROJECT = Path("/home/passos/Workspace/java-todo-list")
DEFAULT_RUNS_DIR = PROJECT_ROOT / ".agent" / "runs"
IGNORED_NAMES = {
    ".git", ".idea", ".vscode", ".gradle", ".mvn-cache", "node_modules",
    "target", "build", "dist", "__pycache__", ".venv", ".agent",
}


def _run_compose(task_dir: Path, args: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    command = ["docker", "compose", "-f", str(task_dir / "compose.yaml"), *args]
    return subprocess.run(command, cwd=task_dir, text=True, check=check)


def _copy_project(source: Path, destination: Path) -> tuple[str | None, str | None]:
    revision = None
    worktree_status = None
    git_dir = source / ".git"
    if git_dir.exists():
        result = subprocess.run(
            ["git", "-C", str(source), "rev-parse", "HEAD"],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if result.returncode == 0:
            revision = result.stdout.strip()
            status = subprocess.run(
                ["git", "-C", str(source), "status", "--short"],
                text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False,
            )
            if status.returncode == 0:
                worktree_status = status.stdout.strip()

    shutil.copytree(
        source,
        destination,
        ignore=shutil.ignore_patterns(*IGNORED_NAMES),
        symlinks=True,
    )
    # Every task starts from a local snapshot so `git diff` includes files that
    # were uncommitted in the source checkout without carrying its entire history.
    subprocess.run(["git", "init", "-q", str(destination)], check=True)
    subprocess.run(["git", "-C", str(destination), "config", "user.name", "Feature Agent"], check=True)
    subprocess.run(["git", "-C", str(destination), "config", "user.email", "feature-agent@localhost"], check=True)
    subprocess.run(["git", "-C", str(destination), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(destination), "commit", "-qm", "Task baseline"], check=True)

    # Commands execute as UID/GID 65534 inside Docker. This task copy is the only
    # project data made writable by both the agent and command user.
    for path in [destination, *destination.rglob("*")]:
        if path.is_symlink():
            continue
        if path.is_dir():
            path.chmod(0o777)
        elif path.is_file():
            path.chmod(0o777 if path.stat().st_mode & 0o111 else 0o666)
    return revision, worktree_status


def _compose_file(task_id: str, postgres_password: str, has_schema: bool) -> str:
    root = json.dumps(str(PROJECT_ROOT))
    schema_mount = "      - ./workspace/src/test/resources/schema.sql:/docker-entrypoint-initdb.d/001-schema.sql:ro\n" if has_schema else ""
    return f'''services:
  postgres:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: todo
      POSTGRES_USER: todo
      POSTGRES_PASSWORD: {json.dumps(postgres_password)}
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U todo -d todo"]
      interval: 2s
      timeout: 3s
      retries: 30
    volumes:
{schema_mount}      - pgdata:/var/lib/postgresql/data
    mem_limit: 1g

  agent:
    build:
      context: {root}
      dockerfile: Dockerfile
    depends_on:
      postgres:
        condition: service_healthy
    user: "0:0"
    environment:
      OPENAI_API_KEY: ${{OPENAI_API_KEY:-}}
      OPENAI_MODEL: ${{OPENAI_MODEL:-gpt-6-astra}}
      AGENT_MAX_TURNS: ${{AGENT_MAX_TURNS:-30}}
      SPRING_DATASOURCE_URL: jdbc:postgresql://postgres:5432/todo
      SPRING_DATASOURCE_USERNAME: todo
      SPRING_DATASOURCE_PASSWORD: {json.dumps(postgres_password)}
      AGENT_WORKSPACE: /workspace
      AGENT_TASK_DIR: /task
    volumes:
      - ./workspace:/workspace
      - .:/task
    working_dir: /workspace
    read_only: true
    tmpfs:
      - /tmp:mode=1777,size=512m
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    cap_add:
      - SETUID
      - SETGID
    mem_limit: 4g
    cpus: 2.0

volumes:
  pgdata:
    name: feature-agent-db-{task_id}
'''


def _docker_available() -> None:
    try:
        subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, check=True)
    except FileNotFoundError as exc:
        raise RuntimeError("Docker CLI was not found. Install Docker and the Compose plugin.") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError("Docker daemon is not available. Start Docker and try again. " + exc.stderr.strip()) from exc


def command_run(args: argparse.Namespace) -> int:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("Set OPENAI_API_KEY before starting a task.", file=sys.stderr)
        return 2
    _docker_available()

    source = Path(args.project).expanduser().resolve()
    if not source.is_dir():
        print(f"Project directory does not exist: {source}", file=sys.stderr)
        return 2
    if source == PROJECT_ROOT or PROJECT_ROOT in source.parents:
        print("Use a target project directory outside the agent implementation repository.", file=sys.stderr)
        return 2

    runs_dir = Path(args.runs_dir).expanduser().resolve()
    runs_dir.mkdir(parents=True, exist_ok=True)
    task_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    task_dir = runs_dir / task_id
    task_dir.mkdir(mode=0o700)
    workspace = task_dir / "workspace"
    try:
        source_revision, source_worktree_status = _copy_project(source, workspace)
        (task_dir / "prompt.txt").write_text(args.prompt.strip() + "\n", encoding="utf-8")
        password = uuid.uuid4().hex
        metadata: dict[str, Any] = {
            "task_id": task_id,
            "status": "preparing",
            "source_project": str(source),
            "source_revision": source_revision,
            "source_worktree_status": source_worktree_status,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "prompt": args.prompt.strip(),
            "model": os.environ.get("OPENAI_MODEL", "gpt-6-astra"),
        }
        (task_dir / "task.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        (task_dir / "compose.yaml").write_text(
            _compose_file(
                task_id,
                password,
                (workspace / "src/test/resources/schema.sql").is_file(),
            ),
            encoding="utf-8",
        )

        print(f"Task: {task_id}\nWorkspace: {workspace}\nBuilding the agent image and starting PostgreSQL...")
        _run_compose(task_dir, ["build", "agent"])
        _run_compose(task_dir, ["up", "-d", "postgres"])
        metadata["status"] = "running"
        (task_dir / "task.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

        agent_log = task_dir / "agent.log"
        with agent_log.open("w", encoding="utf-8") as log:
            command = ["docker", "compose", "-f", str(task_dir / "compose.yaml"), "run", "--rm", "--no-deps", "agent"]
            process = subprocess.Popen(command, cwd=task_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            assert process.stdout is not None
            for line in process.stdout:
                print(line, end="", flush=True)
                log.write(line)
                log.flush()
            exit_code = process.wait()

        result_path = task_dir / "result.json"
        result = json.loads(result_path.read_text(encoding="utf-8")) if result_path.exists() else {
            "status": "failed", "summary": "Agent container exited without writing a result."
        }
        git_status = subprocess.run(
            ["git", "-C", str(workspace), "status", "--short"],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
        ).stdout.strip()
        changed_files = subprocess.run(
            ["git", "-C", str(workspace), "diff", "--name-only", "HEAD"],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
        ).stdout.splitlines()
        untracked_files = subprocess.run(
            ["git", "-C", str(workspace), "ls-files", "--others", "--exclude-standard"],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
        ).stdout.splitlines()
        result["changed_files"] = sorted(set(changed_files + untracked_files))
        result["git_status"] = git_status
        result["workspace"] = str(workspace)
        (task_dir / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        metadata["status"] = result.get("status", "failed")
        metadata["finished_at"] = datetime.now(timezone.utc).isoformat()
        metadata["summary"] = result.get("summary", "")
        metadata["changed_files"] = result["changed_files"]
        metadata["git_status"] = git_status
        metadata["container_exit_code"] = exit_code
        (task_dir / "task.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        _run_compose(task_dir, ["down"], check=False)
        print(f"\nTask {metadata['status']}. Changed files: {len(result['changed_files'])}. Review with: feature-agent show {task_id}")
        return 0 if metadata["status"] == "completed" and exit_code == 0 else 1
    except Exception as exc:
        metadata_path = task_dir / "task.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {"task_id": task_id}
        metadata["status"] = "failed"
        metadata["error"] = str(exc)
        (task_dir / "task.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        _run_compose(task_dir, ["down"], check=False)
        print(f"Task failed: {exc}\nArtifacts retained in {task_dir}", file=sys.stderr)
        return 1


def command_list(args: argparse.Namespace) -> int:
    runs_dir = Path(args.runs_dir).expanduser().resolve()
    if not runs_dir.is_dir():
        print("No tasks yet.")
        return 0
    found = False
    for task_file in sorted(runs_dir.glob("*/task.json"), reverse=True):
        data = json.loads(task_file.read_text(encoding="utf-8"))
        print(f"{data.get('task_id')}  {data.get('status')}  {data.get('summary', '')}")
        found = True
    if not found:
        print("No tasks yet.")
    return 0


def _task_directory(task_id: str, runs_dir: Path) -> Path:
    if not task_id or "/" in task_id or "\\" in task_id or task_id.startswith("."):
        raise ValueError("Invalid task ID.")
    task_dir = runs_dir / task_id
    if task_dir.is_symlink() or task_dir.resolve().parent != runs_dir.resolve():
        raise ValueError("Task path must be a direct child of the runs directory.")
    if not (task_dir / "task.json").is_file():
        raise ValueError(f"Task not found: {task_id}")
    return task_dir


def command_show(args: argparse.Namespace) -> int:
    runs_dir = Path(args.runs_dir).expanduser().resolve()
    try:
        task_dir = _task_directory(args.task_id, runs_dir)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    metadata = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
    print(json.dumps(metadata, indent=2))
    print("\n--- Workspace status ---")
    subprocess.run(["git", "-C", str(task_dir / "workspace"), "status", "--short"], check=False)
    print("\n--- Diff stat ---")
    subprocess.run(["git", "-C", str(task_dir / "workspace"), "diff", "--stat", "HEAD"], check=False)
    print(f"\nWorkspace: {task_dir / 'workspace'}")
    print(f"Logs: {task_dir / 'agent.log'}")
    return 0


def command_clean(args: argparse.Namespace) -> int:
    runs_dir = Path(args.runs_dir).expanduser().resolve()
    try:
        task_dir = _task_directory(args.task_id, runs_dir)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    _run_compose(task_dir, ["down", "--volumes"], check=False)
    shutil.rmtree(task_dir)
    print(f"Removed task {args.task_id} and its scoped Docker volumes.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="feature-agent", description="Run a feature-building agent in a task-scoped Docker workspace.")
    parser.add_argument("--runs-dir", default=str(DEFAULT_RUNS_DIR), help="Directory used to retain task workspaces and logs.")
    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    run_parser = subparsers.add_parser("run", help="Start an agent task.")
    run_parser.add_argument("--project", default=str(DEFAULT_PROJECT), help="Local project directory to copy into the isolated task workspace.")
    prompt_group = run_parser.add_mutually_exclusive_group(required=True)
    prompt_group.add_argument("--prompt", help="Feature request for the agent.")
    prompt_group.add_argument("--prompt-file", help="Read the feature request from a UTF-8 text file.")
    run_parser.set_defaults(handler=command_run)

    list_parser = subparsers.add_parser("list", help="List retained tasks.")
    list_parser.set_defaults(handler=command_list)
    show_parser = subparsers.add_parser("show", help="Show a task summary and workspace diff status.")
    show_parser.add_argument("task_id")
    show_parser.set_defaults(handler=command_show)
    clean_parser = subparsers.add_parser("clean", help="Delete a retained task and its Docker volume.")
    clean_parser.add_argument("task_id")
    clean_parser.set_defaults(handler=command_clean)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if args.subcommand == "run" and args.prompt_file:
        try:
            args.prompt = Path(args.prompt_file).expanduser().read_text(encoding="utf-8")
        except OSError as exc:
            parser.error(f"Could not read prompt file: {exc}")
    if args.subcommand == "run" and not args.prompt.strip():
        parser.error("Prompt must not be empty.")
    try:
        status = args.handler(args)
    except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        print(str(exc), file=sys.stderr)
        status = 1
    raise SystemExit(status)
