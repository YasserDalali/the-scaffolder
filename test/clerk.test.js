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
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'the-scaffolder-clerk-'));
const pkg = (dir) => fs.readJson(path.join(dir, 'package.json'));
const read = (dir, file) => fs.readFile(path.join(dir, file), 'utf8');

test('clerk is offered in the auth prompt', () => {
  const values = CHOICES.auth.map((option) => option.value);
  assert.ok(values.includes('clerk'), 'clerk is not offered by the auth prompt');
  assert.ok(fs.existsSync(path.join(TEMPLATES, 'auth', 'clerk')), 'auth/clerk template is missing');
});

test('the clerk template ships the middleware, the routes, the docs and the keys', async () => {
  const dir = tmp();
  await quiet().generate({
    projectPath: dir,
    projectName: 'clerk-app',
    auth: 'clerk',
    database: 'prisma',
  });

  const project = await pkg(dir);
  assert.match(project.dependencies['@clerk/express'], /^\^2\./);
  assert.ok(project.dependencies.dotenv, 'dotenv is not added, the keys would never load');

  // app.ts mounts Clerk before the routes and mounts the auth router
  const app = await read(dir, 'src/app.ts');
  assert.match(app, /import "dotenv\/config";/);
  assert.match(app, /clerkMiddleware\(\)/);
  assert.match(app, /app\.use\("\/auth", authRouter\)/);
  assert.ok(
    app.indexOf('clerkMiddleware()') < app.indexOf('app.use("/auth"'),
    'clerkMiddleware must run before the routes'
  );

  // the guard, the protected route and the typed session
  const guard = await read(dir, 'src/middleware/auth.ts');
  assert.match(guard, /getAuth\(req\)/);
  assert.match(guard, /status\(401\)/);
  const routes = await read(dir, 'src/routes/auth.ts');
  assert.match(routes, /requireUser/);
  assert.match(routes, /clerkClient\.users\.getUser/);
  assert.match(await read(dir, 'src/types/express.d.ts'), /sessionId\?: string;/);

  // the docs page that says what to fill in
  const docs = await read(dir, 'docs/auth/clerk.md');
  assert.match(docs, /CLERK_SECRET_KEY/);

  // both keys land in env.example once, and the meta files never do
  const env = await read(dir, 'env.example');
  assert.equal((env.match(/^CLERK_PUBLISHABLE_KEY=/gm) ?? []).length, 1);
  assert.equal((env.match(/^CLERK_SECRET_KEY=/gm) ?? []).length, 1);
  assert.ok(!fs.existsSync(path.join(dir, 'package.additions.json')));
  assert.ok(!fs.existsSync(path.join(dir, 'env.additions')));
});

test('the clerk template keeps the modules working next to it', async () => {
  const dir = tmp();
  const result = await quiet().generate({
    projectPath: dir,
    projectName: 'clerk-modules',
    auth: 'clerk',
    database: 'mongoose',
    modules: ['sentry', 'mail', 'docs'],
  });

  assert.deepEqual(result.skipped, []);
  assert.equal(result.applied.auth, 'clerk');
  const project = await pkg(dir);
  assert.ok(project.dependencies['@clerk/express']);
  assert.ok(project.dependencies['mongoose'] || fs.existsSync(path.join(dir, 'src/models/User.ts')));
  assert.ok(fs.existsSync(path.join(dir, 'src/middleware/errorHandler.ts')), 'sentry module did not land');
});
