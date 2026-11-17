# Local Feature Agent

A local CLI that asks an OpenAI model to implement a feature in a copied project workspace. The agent runs in Docker with Java 26, and each task gets its own PostgreSQL service. The original project directory is left unchanged.

## Requirements

- Docker Engine with the Docker Compose plugin
- Python 3.11 or newer on the host
- A valid OpenAI API key with API billing enabled
- The local Java Todo List project at `/home/passos/Workspace/java-todo-list` (or another local project path)

The default model is `gpt-6-astra`. Set `OPENAI_MODEL` to another model available to your API project if needed.

## Run a task

```bash
export OPENAI_API_KEY="your-api-key"
export OPENAI_MODEL="gpt-6-astra"
python3 -m local_agent run \
  --project /home/passos/Workspace/java-todo-list \
  --prompt "Add priority and dueDate to todo items, with filtering and sorting as described in the project plan."
```

The CLI copies the source into `.agent/runs/<task-id>/workspace`, creates a Git baseline for a reviewable diff, builds the agent image, starts PostgreSQL, and runs the agent. The agent has tools to inspect and edit project files and execute commands. The agent process runs in a read-only-root container with only the capabilities needed to drop privileges; project commands run as an unprivileged user without the OpenAI API key in their environment. The task container has no Docker socket.

The project fixture's current integration tests use Testcontainers. The task starts PostgreSQL as a sibling Compose service and mounts the fixture's `src/test/resources/schema.sql` as its initialization script. The agent is instructed to adapt Testcontainers-based tests in its task copy to use this service instead of starting nested containers; the host Docker socket is never mounted into the agent container.

## Review and manage tasks

```bash
python3 -m local_agent list
python3 -m local_agent show <task-id>
python3 -m local_agent clean <task-id>
```

`show` prints task metadata and Git status/diff summary. The full workspace, logs, prompt, and result remain under `.agent/runs/<task-id>` until explicitly cleaned. `clean` deletes that task's workspace and its task-scoped PostgreSQL volume.

## Configuration

- `OPENAI_API_KEY`: required for `run`; passed only to the agent process.
- `OPENAI_MODEL`: model name; defaults to `gpt-6-astra`.
- `AGENT_MAX_TURNS`: model/tool turns per task; defaults to `30`.
- `--runs-dir`: optional host directory for retained task artifacts.

Project build/test commands are chosen by the agent after inspecting the repository instructions. The initial implementation targets the Java 26 fixture; support for configurable runtimes and project manifests is a later extension.
