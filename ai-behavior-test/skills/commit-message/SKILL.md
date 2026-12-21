---
name: commit-message
description: Generate a Conventional Commits message from a git diff or change summary. Use when the user asks to write, draft, or suggest a git commit message.
---

# Commit Message Generator

Write a clear, concise commit message following the Conventional Commits 1.0.0 specification.

## Rules

1. **Header format**: `<type>(<optional-scope>): <description>`
   - Allowed types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`.
   - Use imperative, present-tense mood (e.g., `add`, not `added` or `adds`).
   - Lowercase description, no trailing period.
   - Keep the header line **72 characters or fewer**.
2. **Breaking changes**: Append `!` after the type/scope (e.g., `feat(api)!: ...`) AND include a `BREAKING CHANGE:` footer explaining the impact.
3. **Body (optional)**: Leave one blank line after the header. Briefly explain *why* the change was made when helpful, not a line-by-line repeat of the diff.
4. **Output format**: Return **only** the commit message text inside a single plain text output—no conversational intro, no extra explanation, and no surrounding markdown code fences.
5. **Insufficient context**: If the user gives no actual change description or diff, ask one concise clarifying question instead of inventing a change.
