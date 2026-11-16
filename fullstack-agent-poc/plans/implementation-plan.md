# Local Docker-Based Feature-Building Agent

## 1. Purpose

Build an agent that accepts a natural-language prompt and implements a feature in a software project. The agent runs locally and performs its work inside an isolated Docker environment containing the target project, the tools needed to install dependencies, build and run the project, and any database services the project requires.

This plan defines an initial, practical scope using the local Java Todo List project at `/home/passos/Workspace/java-todo-list` as the first target and integration-test fixture.

## 1.1 Reference Project for Agent Tests

Use the local checkout at `/home/passos/Workspace/java-todo-list` as the initial target project and integration-test fixture. Seed each agent task from a clean copy of this checkout; never let a task modify the source directory. The inspected revision is `314383c` and should be recorded in test configuration so results can be reproduced. Its stack is Java 26, Spring Boot 4.1.2, Maven Wrapper, and PostgreSQL. It has unit, contract, and integration tests, with integration tests using Testcontainers to start PostgreSQL. It also configures PITest mutation testing with an 80% mutation threshold.

Agent integration tests should exercise workspace preparation, Maven build, PostgreSQL-backed tests, implementation of a small API feature request, project checks, and reporting of the resulting diff and status. Keep prompts and expected outcomes in the agent test suite. Any test-only fixture changes must be isolated and documented. The project already uses Testcontainers; decide how its tests reach an isolated Docker daemon before locking down the container security design. Do not solve this by silently exposing the host Docker socket to the agent.

## 2. Goals

- Accept a feature request and a target project as inputs.
- Prepare a repeatable Docker-based workspace for the project.
- Give the agent access to the project files and the commands needed to inspect, change, build, and run the project.
- Start required database services and make them reachable from the project container.
- Run appropriate validation and report what changed, what passed, and any unresolved issues.
- Keep project execution isolated from the host as much as practical.

## 3. Initial Non-Goals

- Supporting every programming language, framework, database, or deployment platform in the first release.
- Automatically merging, publishing, or deploying changes.
- Guaranteeing that an agent-generated feature is correct without human review.
- Running untrusted project code without resource and network controls.
- Building a general-purpose cloud agent platform.

## 4. User Workflow

1. The user provides a local project directory or Git repository URL, a feature prompt, and optional project configuration. The initial fixture defaults to `/home/passos/Workspace/java-todo-list`.
2. The runner creates a unique task workspace and copies the project into it (or clones a Git URL). The original source directory is never used as the agent's writable workspace.
3. The runner prepares the project's toolchain and dependencies from a declared project image or manifest. It does not execute inferred setup commands without showing the selected configuration.
4. Docker starts the workspace and declared database services, waits for health checks, and supplies service connection settings to the project.
5. The agent inspects the repository instructions and current state, implements the requested feature, and reports its changes.
6. The runner executes the configured validation commands and records their exit codes and output.
7. The user reviews the diff and task report. The task workspace is retained until the user removes it or an explicit retention policy expires it.

## 5. Proposed Architecture

### Host Runner

A small local CLI coordinates each task in the MVP. It validates inputs, creates a task record and isolated workspace, starts Docker Compose, passes the prompt and project context to the agent, streams logs, and returns a final summary. Project files and logs remain available on the host for review. A local web UI can be considered after the CLI workflow is reliable.

### Agent Runtime Container

The agent runs in a purpose-built container with the selected model/API integration, repository tools, shell access, and language toolchains for the supported project types. Its working directory contains a task-local copy of the target project. Credentials should be passed only when needed and should not be written into the project or image. The agent container must not receive the Docker socket, since that would allow it to control the host's containers.

### Project Runtime and Database Services

For the MVP, use one workspace container for the agent, project toolchain, and application commands. The Java Todo List fixture's existing integration tests use Testcontainers to create PostgreSQL, so the test architecture must provide a task-isolated Docker daemon or a deliberate fixture test profile that connects to a PostgreSQL Compose service. Database images, versions, ports, health checks, and initialization settings must be explicit. Do not mount the host Docker socket into the agent container by default. Additional support services can be added through Compose as a later extension.

### Project Configuration

Define a versioned project manifest (for example, `agent-project.yml`) to declare the runtime image, install/build/test commands, application start command, environment variables, and database services. Treat manifest commands as executable code: only use configuration from the task workspace, make the selected commands visible, and require explicit user confirmation before running a manifest that has not been trusted. Add automatic detection only as a convenience with visible defaults and overrides.

## 6. Key Design Decisions

- **Docker orchestration:** Start with Docker Compose because the workflow needs coordinated application and database services.
- **Workspace handling:** Copy a local project or clone a Git URL into a unique, task-local directory; never give the agent a writable mount of the original project. Report the resulting diff for review.
- **Runtime support:** Start with one well-defined stack selected from the first target project. Add further stacks through documented runtime images or configuration, rather than hard-coding assumptions throughout the runner.
- **Database setup:** Represent databases as explicit, version-pinned services with health checks and task-scoped state. Supply connection settings to the application through environment variables, not source edits.
- **Validation:** Run only configured commands; show them to the user and capture exit codes and output. Separate agent completion from validation success.
- **Agent interface:** Keep the agent orchestration behind a small interface so model/provider choices can change without redesigning Docker lifecycle management.
- **Task lifecycle:** Assign each run a unique ID and retain its workspace, logs, and summary until explicit cleanup or a documented retention period.
- **Integration fixture:** Use the pinned local Java Todo List checkout for end-to-end tests; keep fixture-specific assumptions and prompts versioned with the test suite.
- **Testcontainers boundary:** Resolve how the fixture's Testcontainers tests access Docker without granting the agent unrestricted control over the host daemon.

## 7. Implementation Phases

### Phase 1: Define the First Supported Project

- Use and inspect `/home/passos/Workspace/java-todo-list` as the first supported project and integration-test fixture.
- Pin its initial revision (`314383c`) for repeatable tests and document how the local fixture is refreshed.
- Record Java 26, Spring Boot 4.1.2, Maven Wrapper, PostgreSQL, and Testcontainers-based integration tests in the fixture configuration.
- Resolve whether Testcontainers will use an isolated Docker daemon or the fixture will gain a test profile for an externally managed PostgreSQL service.
- Choose the initial agent/model integration and decide how credentials enter the local runtime.
- Write the initial project manifest format and document its defaults.
- Define task inputs, outputs, workspace retention, and which commands require user trust/confirmation.

**Exit criteria:** The local repository revision is pinned; its reproducible project configuration, documented task input/output contract, Testcontainers execution strategy, and explicit trust policy for setup and validation commands are recorded.

### Phase 2: Build the Local Docker Workspace

- Add the host runner and Compose configuration.
- Create isolated task workspaces and make project changes accessible on the host.
- Build the agent/runtime image with the required tools for the first supported stack.
- Add database service configuration, health checks, and connection environment variables where required.
- Capture container logs, report service readiness failures, and implement safe task cleanup without deleting retained workspaces.

**Exit criteria:** A user can start and stop a workspace locally, and the project plus required database can run inside it.

### Phase 3: Implement the Agent Task Loop

- Pass the feature prompt, project instructions, and available tools to the agent.
- Allow bounded repository inspection and file editing within the task workspace.
- Provide a controlled command execution path and useful progress/log output.
- Stop cleanly on completion, failure, or configured time/resource limits.
- Define a structured final result containing task status, summary, changed files, validation status, and paths to logs/diff.

**Exit criteria:** The agent can make a small, reviewable feature change in the container and return a structured summary.

### Phase 4: Validate and Report

- Run the configured build, lint, and test commands after implementation.
- Add integration scenarios using the pinned Java Todo List fixture, covering a successful API feature task and at least one setup or validation failure.
- Run the Maven Wrapper's existing unit, contract, and PostgreSQL-backed integration tests. Treat PITest as an optional quality check, not part of every agent task, because mutation runs are resource intensive.
- Preserve command results and changed-file information.
- Report validation failures separately from agent completion, with enough output to diagnose them.
- Leave the modified workspace intact for user review.

**Exit criteria:** Each task produces a usable change summary and reproducible validation results.

### Phase 5: Harden and Extend

- Add timeouts, CPU/memory limits, non-root execution, scoped mounts, and safe cleanup.
- Define network policy explicitly: allow required model and package registry access while limiting access to host services and unrelated local networks.
- Decide how to prevent secrets from appearing in logs and how to handle credentials needed by private repositories or package registries.
- Add support for additional language runtimes and database types based on project demand.
- Improve project detection, caching, resumability, and task observability as needed.

**Exit criteria:** The workflow has documented security boundaries and supports additional project configurations without destabilizing the first supported stack.

## 8. Functional Requirements

- Accept a prompt and project source, with optional setup and validation configuration.
- Provide the agent with project files and a working shell inside Docker.
- Support project dependency installation and application build/run commands.
- Start required database dependencies and expose their connection details to the project.
- Support the fixture's Java 26 and Maven Wrapper requirements, and run its PostgreSQL-backed integration tests through the selected Testcontainers strategy.
- Keep task output and changes accessible to the user after completion.
- Return success/failure status, changed files, and validation results.
- Preserve the original project source unchanged and provide a diff against its initial state.
- Identify workspace, image build, service startup, agent, and validation failures as separate task states.

## 9. Operational and Safety Requirements

- Do not mount the host filesystem more broadly than the task requires.
- Do not expose the Docker socket or host credentials to the agent container.
- Use a task-local project copy and task-scoped database volumes; make any cleanup action clear and predictable.
- Do not bake API keys or other secrets into container images or commit them to the project.
- Run containers with non-root users where feasible and apply resource limits.
- Make network access configurable because dependency installation and model access may require it; prevent unrestricted access to host-local services where feasible.
- Treat project scripts and manifest commands as executable code and apply a documented trust/confirmation policy.
- Use unique task names, scoped volumes, and predictable cleanup behavior.
- Preserve logs needed to understand failures without exposing secrets.
- Make it clear that the user reviews and accepts the generated changes.

## 10. Open Questions

- Should Testcontainers use an isolated Docker-in-Docker daemon, or should the fixture add a test profile that uses a PostgreSQL service managed by the runner?
- Should input projects be local directories, Git URLs, or both?
- Which model/provider and agent framework should power the task loop?
- Should the runner be a CLI only, or is a local web interface required?
- What level of network access is acceptable during agent execution?
- What is the task workspace retention policy, and who triggers cleanup?
- Which project setup commands can run automatically, and which require confirmation?

## 11. Definition of Done for the First Usable Version

- A user can provide a feature prompt and a configured project.
- The pinned Java Todo List fixture builds with Java 26 and Maven Wrapper in its task workspace.
- The runner makes an isolated copy of the project, preserving the original source unchanged.
- The runner executes the fixture's PostgreSQL-backed integration tests using the selected Testcontainers strategy.
- The agent can inspect and modify the project within the task workspace.
- The configured validation commands run and their results are captured.
- The user can inspect the resulting diff on the host.
- Startup, agent, and validation failures are distinguishable in the task report.
- Failures and limitations are reported without losing the task workspace, diff, or logs.
- A documented cleanup operation removes a task and its scoped resources without affecting other tasks.
