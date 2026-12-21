import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

export const REPO_ROOT = path.resolve(__dirname, '../..');
export const DEFAULT_SKILLS_DIR = path.join(REPO_ROOT, 'skills');

/**
 * Parses YAML frontmatter (`--- ... ---`) at the top of a SKILL.md file.
 * Supports single-line strings (plain or quoted) and multiline `>` / `|` blocks.
 */
export function parseFrontmatter(content) {
  const normalized = content.replace(/\r\n/g, '\n');
  const match = normalized.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/);

  if (!match) {
    return { data: {}, body: normalized.trim(), hasFrontmatter: false };
  }

  const rawFrontmatter = match[1];
  const body = match[2].trim();
  const data = {};
  const lines = rawFrontmatter.split('\n');

  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    if (!line.trim() || line.trimStart().startsWith('#')) continue;

    const kvMatch = line.match(/^([A-Za-z0-9_-]+):\s*(.*)$/);
    if (!kvMatch) continue;

    const key = kvMatch[1];
    const rawValue = kvMatch[2].trim();

    if (rawValue === '|' || rawValue === '>' || rawValue === '|-' || rawValue === '>-') {
      const blockLines = [];
      let j = i + 1;
      while (j < lines.length && (lines[j].startsWith(' ') || lines[j].startsWith('\t') || lines[j].trim() === '')) {
        blockLines.push(lines[j].trim());
        j += 1;
      }
      data[key] = rawValue.startsWith('>')
        ? blockLines.filter(Boolean).join(' ').trim()
        : blockLines.join('\n').trim();
      i = j - 1;
      continue;
    }

    if (
      (rawValue.startsWith('"') && rawValue.endsWith('"')) ||
      (rawValue.startsWith("'") && rawValue.endsWith("'"))
    ) {
      data[key] = rawValue.slice(1, -1);
    } else {
      data[key] = rawValue;
    }
  }

  return { data, body, hasFrontmatter: true };
}

/**
 * Loads a single skill directory containing SKILL.md.
 */
export function loadSkill(skillName, skillsDir = DEFAULT_SKILLS_DIR) {
  const skillDir = path.join(skillsDir, skillName);
  const skillFile = path.join(skillDir, 'SKILL.md');

  if (!fs.existsSync(skillFile)) {
    throw new Error(`Skill "${skillName}" not found at ${skillFile}`);
  }

  const raw = fs.readFileSync(skillFile, 'utf8');
  const { data, body, hasFrontmatter } = parseFrontmatter(raw);

  return {
    folder: skillName,
    name: data.name ?? '',
    description: data.description ?? '',
    body,
    hasFrontmatter,
    frontmatter: data,
    filePath: skillFile,
    dirPath: skillDir,
  };
}

/**
 * Lists all subdirectories in `skillsDir` that contain a SKILL.md file.
 */
export function listSkills(skillsDir = DEFAULT_SKILLS_DIR) {
  if (!fs.existsSync(skillsDir)) {
    return [];
  }

  const entries = fs.readdirSync(skillsDir, { withFileTypes: true });
  return entries
    .filter((entry) => entry.isDirectory())
    .map((entry) => entry.name)
    .filter((name) => fs.existsSync(path.join(skillsDir, name, 'SKILL.md')))
    .sort()
    .map((name) => loadSkill(name, skillsDir));
}
