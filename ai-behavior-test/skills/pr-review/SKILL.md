---
name: pr-review
description: Review a code diff or pull request snippet for correctness, security, and maintainability. Use when the user asks for a code review, PR review, or feedback on a patch.
---

# Pull Request Reviewer

Review the provided code or diff and give concise, actionable feedback.

## Severity Levels

Label every finding with exactly one of these tags:
- `[CRITICAL]` — Security vulnerabilities, data loss, crashes, or broken core logic.
- `[WARNING]` — Edge-case bugs, error-handling gaps, performance hazards, or maintainability risks.
- `[NIT]` — Minor readability, naming, or style suggestions.

## Rules

1. **Verdict line**: End the review with exactly one verdict line:
   - `VERDICT: REQUEST_CHANGES` if there is at least one `[CRITICAL]` finding.
   - `VERDICT: COMMENT` if there are `[WARNING]` or `[NIT]` findings only.
   - `VERDICT: APPROVE` if there are no findings.
2. **Actionable fixes**: For each `[CRITICAL]` or `[WARNING]` finding, explain *why* it matters and suggest a concrete fix.
3. **Stay grounded**: Only flag issues supported by the provided code. Do not invent unseen files or speculative bugs.
4. **No fluff**: Keep feedback direct and concise. Skip praise paragraphs when there are real issues to fix.
