import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'fs-extra';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'url';

import Generator from '../src/lib/generator.js';
import { CHOICES } from '../src/lib/prompt.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const TEMPLATES = path.join(ROOT, 'src', 'templates');

const quiet = () => new Generator({ quiet: true });
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'saas-generator-'));
const pkg = (dir) => fs.readJson(path.join(dir, 'package.json'));
const read = (dir, file) => fs.readFile(path.join(dir, file), 'utf8');
const ALL_MODULES = CHOICES.modules.map((option) => option.value);

function walk(dir, base = dir, out = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(full, base, out);
    else out.push(path.relative(base, full));
  }
  return out;
}

test('every option the prompt offers has a template, and none is disabled', () => {
  for (const [kind, options] of Object.entries(CHOICES)) {
    assert.ok(options.length > 0, `${kind} offers no options`);
    for (const option of options) {
      assert.equal(option.disabled, undefined, `${kind}/${option.value} is still disabled`);
      assert.ok(
        fs.existsSync(path.join(TEMPLATES, kind, option.value)),
        `${kind}/${option.value} has no template directory`
      );
    }
  }
});

test('every template directory is offered by the prompt', () => {
  const offered = new Set(
    Object.entries(CHOICES).flatMap(([kind, options]) => options.map((o) => `${kind}/${o.value}`))
  );
  for (const kind of ['auth', 'database', 'modules']) {
    for (const name of fs.readdirSync(path.join(TEMPLATES, kind))) {
      assert.ok(offered.has(`${kind}/${name}`), `${kind}/${name} is not in the prompt`);
    }
  }
});

test('every package.additions.json parses and only uses known fields', () => {
  for (const kind of ['auth', 'database', 'modules']) {
    for (const name of fs.readdirSync(path.join(TEMPLATES, kind))) {
      const file = path.join(TEMPLATES, kind, name, 'package.additions.json');
      if (!fs.existsSync(file)) continue;
      const additions = fs.readJsonSync(file);
      for (const field of Object.keys(additions)) {
        assert.ok(
          ['dependencies', 'devDependencies', 'scripts'].includes(field),
          `${kind}/${name} sets an unsupported field: ${field}`
        );
      }
    }
  }
});

test('every template ships code and no empty file', () => {
  for (const kind of ['auth', 'database', 'modules']) {
    for (const name of fs.readdirSync(path.join(TEMPLATES, kind))) {
      const dir = path.join(TEMPLATES, kind, name);
      const files = walk(dir);
      assert.ok(files.length > 0, `${kind}/${name} is empty`);
      for (const file of files) {
        assert.ok(fs.statSync(path.join(dir, file)).size > 0, `${kind}/${name}/${file} is empty`);
      }
    }
  }
});

test('generates the base project on its own', async () => {
  const dir = tmp();
  const result = await quiet().generate({ projectPath: dir, projectName: 'bare-app' });

  assert.ok(fs.existsSync(path.join(dir, 'src', 'app.ts')));
  assert.ok(fs.existsSync(path.join(dir, 'tsconfig.json')));
  assert.equal((await pkg(dir)).name, 'bare-app');
  assert.deepEqual(result.applied.modules, []);
  assert.deepEqual(result.skipped, []);
});

test('copies the auth, database and module templates it is given', async () => {
  const dir = tmp();
  await quiet().generate({
    projectPath: dir,
    projectName: 'full-app',
    auth: 'auth0',
    database: 'dynamodb',
    modules: ['websocket', 'ocr', 'analytics', 'sentry'],
  });

  assert.match(await read(dir, "src/middleware/auth.ts"), /express-oauth2-jwt-bearer/);
  assert.ok(fs.existsSync(path.join(dir, 'src/lib/dynamodb.ts')));
  assert.ok(fs.existsSync(path.join(dir, 'src/models/User.ts')));
  assert.ok(fs.existsSync(path.join(dir, 'src/services/socketService.ts')));
  assert.ok(fs.existsSync(path.join(dir, 'src/services/ocrService.ts')));
  assert.ok(fs.existsSync(path.join(dir, 'src/routes/ocr.ts')));
  assert.ok(fs.existsSync(path.join(dir, 'src/services/analyticsService.ts')));
  assert.ok(fs.existsSync(path.join(dir, 'src/instrument.ts')));
});

test('merges dependencies, devDependencies and scripts from every template', async () => {
  const dir = tmp();
  await quiet().generate({
    projectPath: dir,
    projectName: 'merged',
    auth: 'cognito',
    database: 'dynamodb',
    modules: ['docs', 'ocr', 'sentry'],
  });
  const merged = await pkg(dir);

  assert.equal(merged.dependencies['aws-jwt-verify'], '^4.0.1');
  assert.equal(merged.dependencies['@aws-sdk/lib-dynamodb'], '^3.850.0');
  assert.equal(merged.dependencies['tesseract.js'], '^6.0.1');
  assert.equal(merged.dependencies['swagger-ui-express'], '^5.0.1');
  assert.equal(merged.dependencies['@sentry/node'], '^9.40.0');
  assert.equal(merged.devDependencies['@types/multer'], '^2.0.0');
  assert.equal(merged.devDependencies['@types/express'], '^5.0.3');
  assert.ok(merged.scripts['docs:build'], 'docs scripts merged');
  assert.ok(merged.scripts['db:ping'], 'dynamodb scripts merged');
  assert.ok(merged.scripts['dev'], 'base scripts kept');
});

test('every module can be selected together', async () => {
  const dir = tmp();
  const result = await quiet().generate({
    projectPath: dir,
    projectName: 'everything',
    auth: 'supabase',
    database: 'mongoose',
    modules: ALL_MODULES,
  });
  assert.deepEqual(result.skipped, []);
  assert.deepEqual(result.applied.modules, ALL_MODULES);
  assert.equal((await pkg(dir)).dependencies['mixpanel'], '^0.18.1');
});

test('template meta files never land in the generated project', async () => {
  const dir = tmp();
  await quiet().generate({
    projectPath: dir,
    projectName: 'clean',
    auth: 'jwt',
    database: 'prisma',
    modules: ALL_MODULES,
  });
  const leftovers = walk(dir).filter(
    (file) => file.endsWith('package.additions.json') || file.endsWith('env.additions')
  );
  assert.deepEqual(leftovers, []);
});

test('appends each template env block once and never repeats a variable', async () => {
  const dir = tmp();
  await quiet().generate({
    projectPath: dir,
    projectName: 'env',
    auth: 'auth0',
    database: 'dynamodb',
    modules: ['ocr', 'sentry'],
  });
  const env = await read(dir, "env.example");

  for (const key of ['AUTH0_AUDIENCE', 'AWS_REGION', 'USERS_TABLE', 'OCR_LANG', 'SENTRY_DSN']) {
    const hits = env.split('\n').filter((line) => line.startsWith(`${key}=`));
    assert.equal(hits.length, 1, `${key} appears ${hits.length} times`);
  }
  const domain = env.split('\n').filter((line) => line.startsWith('AUTH0_DOMAIN='));
  assert.equal(domain.length, 1, 'AUTH0_DOMAIN comes from the base env.example only once');
});

test('an unknown template is skipped with a warning instead of failing', async () => {
  const dir = tmp();
  const result = await quiet().generate({
    projectPath: dir,
    projectName: 'unknown',
    auth: 'jwt',
    database: 'sqlite-that-does-not-exist',
    modules: ['not-a-module'],
  });

  assert.deepEqual(result.skipped, ['database/sqlite-that-does-not-exist', 'modules/not-a-module']);
  assert.equal(result.warnings.length, 2);
  assert.equal(result.applied.auth, 'jwt');
  assert.ok(fs.existsSync(path.join(dir, 'src/middleware/auth.ts')));
});

test('an empty project name leaves the base package name alone', async () => {
  const dir = tmp();
  await quiet().generate({ projectPath: dir, projectName: '' });
  assert.equal((await pkg(dir)).name, 'base');
});

test('the CLI reports the package version', () => {
  const version = fs.readJsonSync(path.join(ROOT, 'package.json')).version;
  const printed = execFileSync(process.execPath, [path.join(ROOT, 'bin/cli.js'), '--version'], {
    encoding: 'utf8',
  }).trim();
  assert.equal(printed, version);
});

test('the CLI documents its argument', () => {
  const help = execFileSync(process.execPath, [path.join(ROOT, 'bin/cli.js'), '--help'], {
    encoding: 'utf8',
  });
  assert.match(help, /project-name/);
});
