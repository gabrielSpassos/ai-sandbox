import { loadSkill } from '../lib/skills.mjs';

/**
 * Promptfoo prompt function that loads `skills/<vars.skill>/SKILL.md`
 * as the system instructions and passes `vars.input` as the user message.
 */
export default function skillPrompt(context) {
  const { skill: skillName, input } = context.vars;
  if (!skillName) {
    throw new Error('Missing required test var: "skill"');
  }

  const skill = loadSkill(skillName);
  return [
    { role: 'system', content: skill.body },
    { role: 'user', content: input },
  ];
}
