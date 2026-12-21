import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';

import { listSkills, loadSkill, parseFrontmatter } from '../evals/lib/skills.mjs';
import routingPrompt from '../evals/prompts/routing-prompt.mjs';
import skillPrompt from '../evals/prompts/skill-prompt.mjs';
import { validateAllSkills, validateSkill } from '../scripts/validate-skills.mjs';

test('parseFrontmatter parses single-line and multiline YAML scalars', () => {
  const input = [
    '---',
    'name: sample-skill',
    'description: >',
    '  First line of description',
    '  second line of description.',
    '---',
    '',
    '# Sample Skill',
    '',
    'Follow these instructions.',
  ].join('\n');

  const result = parseFrontmatter(input);
  assert.equal(result.hasFrontmatter, true);
  assert.equal(result.data.name, 'sample-skill');
  assert.equal(result.data.description, 'First line of description second line of description.');
  assert.equal(result.body, '# Sample Skill\n\nFollow these instructions.');
});

test('all repository skills pass validation', () => {
  const { valid, results, fatalError } = validateAllSkills();
  assert.equal(fatalError, null);
  assert.ok(results.length >= 2);
  assert.equal(valid, true, JSON.stringify(results, null, 2));
});

test('validateSkill catches missing frontmatter, name mismatch, and broken links', () => {
  const tempDir = fs.mkdtempSync(path.join(os.tmpdir(), 'skill-test-'));
  const skillDir = path.join(tempDir, 'my-skill');
  fs.mkdirSync(skillDir);
  fs.writeFileSync(
    path.join(skillDir, 'SKILL.md'),
    [
      '---',
      'name: wrong-name',
      'description: Too short',
      '---',
      '',
      'See [missing guide](./references/missing.md).',
    ].join('\n'),
  );

  try {
    const skill = loadSkill('my-skill', tempDir);
    const errors = validateSkill(skill);
    assert.ok(errors.some((e) => e.includes('match folder name')));
    assert.ok(errors.some((e) => e.includes('very short')));
    assert.ok(errors.some((e) => e.includes('Broken relative link')));
  } finally {
    fs.rmSync(tempDir, { recursive: true, force: true });
  }
});

test('routingPrompt includes all skills and user request', () => {
  const skills = listSkills();
  const messages = routingPrompt({ vars: { request: 'Review this diff' } });

  assert.equal(messages.length, 2);
  assert.equal(messages[0].role, 'system');
  assert.equal(messages[1].role, 'user');
  assert.equal(messages[1].content, 'Review this diff');

  for (const skill of skills) {
    assert.ok(messages[0].content.includes(`- ${skill.name}:`));
  }
});

test('skillPrompt loads target skill body as system instructions', () => {
  const messages = skillPrompt({
    vars: { skill: 'commit-message', input: 'Added dark mode toggle' },
  });

  assert.equal(messages.length, 2);
  assert.equal(messages[0].role, 'system');
  assert.match(messages[0].content, /Conventional Commits/);
  assert.equal(messages[1].role, 'user');
  assert.equal(messages[1].content, 'Added dark mode toggle');
});
