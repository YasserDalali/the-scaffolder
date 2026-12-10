#!/usr/bin/env node
/**
 * Generate one project per auth layer with every module, install it and
 * type-check it. This is the check that catches a template pinning a version
 * that does not exist, or code that stopped compiling against a dependency.
 *
 * Run from the repo root:  npm run verify   (needs network for the installs)
 */
import { execFileSync } from 'child_process';
import fs from 'fs-extra';
import os from 'os';
import path from 'path';
import { fileURLToPath } from 'url';

import Generator from '../src/lib/generator.js';
import { CHOICES } from '../src/lib/prompt.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const ALL_MODULES = CHOICES.modules.map((option) => option.value);
const run = (cmd, args, cwd) =>
  execFileSync(cmd, args, { cwd, stdio: 'pipe', encoding: 'utf8' });

async function verify(auth) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), `verify-${auth}-`));
  const generator = new Generator({ quiet: true });
  await generator.generate({
    projectPath: dir,
    projectName: `verify-${auth}`,
    auth,
    // mongoose, not prisma: @prisma/client has no types until `prisma generate`
    database: CHOICES.database[1].value,
    modules: ALL_MODULES,
  });

  // the base template ships a lock file from its own install; drop it so npm
  // resolves from the merged package.json
  await fs.remove(path.join(dir, 'package-lock.json'));
  run('npm', ['install', '--ignore-scripts', '--no-audit', '--no-fund'], dir);
  run(path.join(ROOT, 'node_modules/.bin/tsc'), ['--noEmit'], dir);
  return dir;
}

const results = [];
for (const { value: auth } of CHOICES.auth) {
  process.stdout.write(`${auth.padEnd(10)} `);
  try {
    const dir = await verify(auth);
    results.push([auth, 'ok', dir]);
    console.log('type-checks');
  } catch (error) {
    results.push([auth, 'failed', '']);
    console.log('FAILED');
    console.error(String(error.stdout ?? '').slice(-2000) || error.message);
  }
}

const failed = results.filter(([, state]) => state !== 'ok');
console.log(`\n${results.length - failed.length}/${results.length} auth layers type-check`);
if (failed.length > 0) {
  process.exit(1);
}
