#!/usr/bin/env node
import { readFileSync } from 'fs';
import { program } from 'commander';
import Generator from '../src/lib/generator.js';

const { version } = JSON.parse(
  readFileSync(new URL('../package.json', import.meta.url), 'utf8')
);

program
  .name('scaffolder')
  .version(version)
  .description('The Scaffolder: generate a Node.js, Express and TypeScript SaaS project')
  .argument('<project-name>', 'The name of the project, or . for the current directory')
  .action(async (projectName) => {
    const generator = new Generator();
    await generator.run(projectName);
  });

program.parse();
