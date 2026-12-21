import { listSkills } from '../lib/skills.mjs';

/**
 * Promptfoo prompt function that presents all available skills (name + description)
 * and asks the model to select the single matching skill, or "none".
 */
export default function routingPrompt(context) {
  const skills = listSkills();
  const catalog = skills
    .map((skill) => `- ${skill.name}: ${skill.description}`)
    .join('\n');

  const systemMessage = [
    'You are a skill router for an AI coding assistant.',
    'Given the available skills below, decide which single skill should be activated for the user request.',
    'Respond with ONLY the exact skill name, or `none` if no skill applies.',
    'Do not add punctuation, quotes, or explanation.',
    '',
    'Available skills:',
    catalog,
  ].join('\n');

  return [
    { role: 'system', content: systemMessage },
    { role: 'user', content: context.vars.request },
  ];
}
