#!/usr/bin/env node
import { readFileSync } from 'fs';
import { program } from 'commander';
import Generator from '../src/lib/generator.js';

const { version } = JSON.parse(
  readFileSync(new URL('../package.json', import.meta.url), 'utf8')
);

program
  .version(version)
  .argument('<project-name>', 'The name of the project, or . for the current directory')
  .description('Generate a Node.js, Express and TypeScript SaaS project')
  .action(async (projectName) => {
    const generator = new Generator();
    await generator.run(projectName);
  });

program.parse();
