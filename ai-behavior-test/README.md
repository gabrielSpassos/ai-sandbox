# AI Skill Behavior Test

A lightweight harness for testing **Agent Skills (`SKILL.md`)** across three layers:

1. **Structure** (`scripts/validate-skills.mjs`) — offline checks for valid YAML frontmatter, kebab-case naming matching folder name, non-empty descriptions/bodies, and valid relative links.
2. **Routing / Trigger accuracy** (`evals/routing.promptfooconfig.yaml`) — Promptfoo eval checking whether the model picks the right skill (or `none`) from each skill's description.
3. **Behavior / Instruction following** (`evals/skills/*.yaml`) — Promptfoo evals loading each skill's `SKILL.md` as system instructions and asserting outputs with regex, JavaScript, substring checks, and `llm-rubric` (LLM-as-judge).

## Structure

```text
├── skills/
│   ├── commit-message/SKILL.md       # Sample skill: Conventional Commits generator
│   └── pr-review/SKILL.md            # Sample skill: Severity-tagged PR reviewer
├── evals/
│   ├── lib/skills.mjs                # Frontmatter parser & SKILL.md loader
│   ├── prompts/
│   │   ├── routing-prompt.mjs        # Dynamic prompt listing all available skills
│   │   └── skill-prompt.mjs          # Dynamic prompt loading vars.skill body
│   ├── routing.promptfooconfig.yaml  # Trigger/routing eval suite
│   └── skills/
│       ├── commit-message.yaml       # Behavior eval for commit-message
│       └── pr-review.yaml            # Behavior eval for pr-review
├── scripts/validate-skills.mjs       # Static SKILL.md validator
└── test/skills.test.mjs              # Offline unit tests (node --test)
```

## How the Evals Work

The Promptfoo configs do not hardcode prompts—they read your `skills/*/SKILL.md` files dynamically:

```text
skills/<name>/SKILL.md
        │
        ▼  (parsed by evals/lib/skills.mjs)
  .mjs prompt function  ──►  OpenAI (gpt-4o-mini)  ──►  assertions (regex / js / llm-rubric)
```

- **Routing eval** (`evals/routing.promptfooconfig.yaml`) — `evals/prompts/routing-prompt.mjs` lists every skill's `name` and `description` and checks that the model returns the matching skill name (or `none`) using exact `equals` assertions.
- **Behavior evals** (`evals/skills/*.yaml`) — `evals/prompts/skill-prompt.mjs` injects the target `SKILL.md` body as the system message and sends each test case's `input` as the user message. Outputs are checked with both deterministic rules (`regex`, `contains`, `javascript`) and LLM-as-judge (`llm-rubric`).

Whenever you edit a `SKILL.md`, run `npm run eval` to verify triggering and behavior, then `npm run view` to inspect results in the Promptfoo UI.

## Setup

1. Dependencies are already installed via `npm install`.
2. Copy `.env.example` to `.env` (or export `OPENAI_API_KEY` in your shell):

```bash
cp .env.example .env
# edit .env and set OPENAI_API_KEY=sk-...
```

> Promptfoo automatically reads `OPENAI_API_KEY` from your environment (or pass `--env-file .env`).

## Running Checks & Evals

### Offline checks (no API key needed)

```bash
npm run validate   # Validate all skills/*/SKILL.md files
npm test           # Run unit tests for parser, validator, and prompt loaders
npm run check      # Run both validate and test
```

```
npm run check

> ai-skill-behavior-test@1.0.0 check
> npm run validate && npm run test


> ai-skill-behavior-test@1.0.0 validate
> node scripts/validate-skills.mjs

PASS  commit-message/SKILL.md
PASS  pr-review/SKILL.md

Validated 2 skill(s) successfully.

> ai-skill-behavior-test@1.0.0 test
> node --test test/*.test.mjs

✔ parseFrontmatter parses single-line and multiline YAML scalars (1.235692ms)
✔ all repository skills pass validation (0.931554ms)
✔ validateSkill catches missing frontmatter, name mismatch, and broken links (0.691925ms)
✔ routingPrompt includes all skills and user request (0.662569ms)
✔ skillPrompt loads target skill body as system instructions (0.361198ms)
ℹ tests 5
ℹ suites 0
ℹ pass 5
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 76.224062
```

### Live LLM evals (requires `OPENAI_API_KEY`)

```bash
npm run eval:routing         # Test skill triggering / routing
npm run eval:commit-message  # Test commit-message behavior
npm run eval:pr-review       # Test pr-review behavior
npm run eval                 # Run all eval suites
npm run view                 # Open Promptfoo web UI to inspect results
```

To run with your `.env` file directly using Node/Promptfoo:

```bash
npx promptfoo eval -c evals/routing.promptfooconfig.yaml --env-file .env
```

To test against a different OpenAI model without editing the YAML, pass `--model` or update `providers` in the YAML config (for example, `openai:gpt-4.1-mini` or `openai:gpt-4o`).

## Adding a New Skill to Test

1. Create `skills/<your-skill>/SKILL.md` with YAML frontmatter (`name` matching folder name, clear `description` explaining *when* to trigger).
2. Run `npm run validate` to verify structure and links.
3. Add positive/negative trigger cases for `<your-skill>` to `evals/routing.promptfooconfig.yaml`.
4. Copy `evals/skills/commit-message.yaml` to `evals/skills/<your-skill>.yaml`, change `defaultTest.vars.skill` to `<your-skill>`, and define deterministic + `llm-rubric` assertions.
5. Add an `eval:<your-skill>` script in `package.json`.
