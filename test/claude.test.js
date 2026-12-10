import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'fs-extra';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import Generator from '../src/lib/generator.js';
import { CHOICES } from '../src/lib/prompt.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const TEMPLATES = path.join(ROOT, 'src', 'templates');

const quiet = () => new Generator({ quiet: true });
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'the-scaffolder-claude-'));
const pkg = (dir) => fs.readJson(path.join(dir, 'package.json'));
const read = (dir, file) => fs.readFile(path.join(dir, file), 'utf8');

test('claude is offered in the modules prompt, next to gemini', () => {
  const values = CHOICES.modules.map((option) => option.value);
  assert.ok(values.includes('claude'), 'claude is not offered by the modules prompt');
  assert.ok(values.includes('gemini-ai'), 'gemini was removed from the modules prompt');
  assert.ok(fs.existsSync(path.join(TEMPLATES, 'modules', 'claude')), 'modules/claude is missing');
});

test('the claude module ships the sdk, the service, the route, the key and the docs', async () => {
  const dir = tmp();
  await quiet().generate({
    projectPath: dir,
    projectName: 'claude-app',
    auth: 'jwt',
    database: 'prisma',
    modules: ['claude'],
  });

  const project = await pkg(dir);
  assert.match(project.dependencies['@anthropic-ai/sdk'], /^\^1\./);

  const service = await read(dir, 'src/services/claude.ts');
  assert.match(service, /new Anthropic\(\{ apiKey \}\)/);
  assert.match(service, /messages\.create\(/);
  assert.match(service, /claude-sonnet-5-5/);
  assert.match(service, /usage/);

  const route = await read(dir, 'src/routes/claude.ts');
  assert.match(route, /callClaude\(\{ prompt, data, system \}\)/);
  assert.match(route, /status\(400\)/);
  assert.match(route, /status\(502\)/);

  const docs = await read(dir, 'docs/ai/claude.md');
  assert.match(docs, /ANTHROPIC_API_KEY/);
  assert.match(docs, /app\.use\("\/ai", claudeRouter\)/);

  const env = await read(dir, 'env.example');
  assert.equal((env.match(/^ANTHROPIC_API_KEY=/gm) ?? []).length, 1);
});

test('claude and gemini can be selected together', async () => {
  const dir = tmp();
  const result = await quiet().generate({
    projectPath: dir,
    projectName: 'both-ai',
    auth: 'jwt',
    database: 'mongoose',
    modules: ['gemini-ai', 'claude'],
  });

  assert.deepEqual(result.skipped, []);
  assert.deepEqual(result.applied.modules.sort(), ['claude', 'gemini-ai']);
  const project = await pkg(dir);
  assert.ok(project.dependencies['@anthropic-ai/sdk']);
  assert.ok(project.dependencies['@google/genai']);
  const env = await read(dir, 'env.example');
  assert.equal((env.match(/^ANTHROPIC_API_KEY=/gm) ?? []).length, 1);
});
