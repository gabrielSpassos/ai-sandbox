import fs from 'node:fs';
import path from 'node:path';
import { DEFAULT_SKILLS_DIR, loadSkill } from '../evals/lib/skills.mjs';

const KEBAB_CASE_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const MARKDOWN_LINK_RE = /\[[^\]]+\]\(([^)]+)\)/g;

export function validateSkill(skill) {
  const errors = [];

  if (!skill.hasFrontmatter) {
    errors.push('Missing YAML frontmatter block (`--- ... ---`).');
  }

  if (!skill.name) {
    errors.push('Frontmatter is missing required field `name`.');
  } else {
    if (!KEBAB_CASE_RE.test(skill.name)) {
      errors.push(`Skill name "${skill.name}" must be lowercase kebab-case.`);
    }
    if (skill.name !== skill.folder) {
      errors.push(`Skill name "${skill.name}" must match folder name "${skill.folder}".`);
    }
  }

  if (!skill.description) {
    errors.push('Frontmatter is missing required field `description`.');
  } else if (skill.description.length < 20) {
    errors.push('Field `description` is very short (< 20 chars); include clear trigger guidance.');
  }

  if (!skill.body) {
    errors.push('SKILL.md body is empty.');
  }

  for (const match of skill.body.matchAll(MARKDOWN_LINK_RE)) {
    const target = match[1].trim().split('#')[0];
    if (!target || /^(https?:|mailto:|file:)/.test(target)) continue;

    const resolved = path.resolve(skill.dirPath, target);
    if (!fs.existsSync(resolved)) {
      errors.push(`Broken relative link "${target}" (resolved to ${resolved}).`);
    }
  }

  return errors;
}

export function validateAllSkills(skillsDir = DEFAULT_SKILLS_DIR) {
  if (!fs.existsSync(skillsDir)) {
    return { valid: false, results: [], fatalError: `Skills directory not found: ${skillsDir}` };
  }

  const dirs = fs
    .readdirSync(skillsDir, { withFileTypes: true })
    .filter((entry) => entry.isDirectory())
    .map((entry) => entry.name)
    .sort();

  if (dirs.length === 0) {
    return { valid: false, results: [], fatalError: `No skill directories found in ${skillsDir}` };
  }

  const results = dirs.map((folder) => {
    const skillFile = path.join(skillsDir, folder, 'SKILL.md');
    if (!fs.existsSync(skillFile)) {
      return { folder, errors: ['Missing SKILL.md file.'] };
    }
    const skill = loadSkill(folder, skillsDir);
    return { folder, errors: validateSkill(skill) };
  });

  const valid = results.every((r) => r.errors.length === 0);
  return { valid, results, fatalError: null };
}

function main() {
  const { valid, results, fatalError } = validateAllSkills();

  if (fatalError) {
    console.error(`ERROR: ${fatalError}`);
    process.exit(1);
  }

  for (const result of results) {
    if (result.errors.length === 0) {
      console.log(`PASS  ${result.folder}/SKILL.md`);
    } else {
      console.error(`FAIL  ${result.folder}/SKILL.md`);
      for (const err of result.errors) {
        console.error(`      - ${err}`);
      }
    }
  }

  if (!valid) {
    process.exit(1);
  }

  console.log(`\nValidated ${results.length} skill(s) successfully.`);
}

const isDirectRun = process.argv[1] && path.resolve(process.argv[1]) === path.resolve(new URL(import.meta.url).pathname);
if (isDirectRun) {
  main();
}
