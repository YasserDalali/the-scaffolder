import fs from 'fs-extra';
import path from 'path';
import { fileURLToPath } from 'url';
import chalk from 'chalk';
import ora from 'ora';
import PromptsManager from './prompt.js';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const TEMPLATES = path.resolve(HERE, '../templates');

// Files a template uses to describe itself. They are read by the generator and
// never copied into the generated project.
const META_FILES = new Set(['package.additions.json', 'env.additions']);

class Generator {
  /**
   * @param {object} [options]
   * @param {PromptsManager} [options.prompts] asks the questions when no config is passed
   * @param {boolean} [options.quiet] silence the spinners and the summary (used by tests)
   */
  constructor({ prompts = new PromptsManager(), quiet = false } = {}) {
    this.prompts = prompts;
    this.quiet = quiet;
  }

  templatePath(...parts) {
    return path.join(TEMPLATES, ...parts);
  }

  spinner(text) {
    if (this.quiet) {
      return { text: '', succeed() {}, warn() {}, fail() {}, stop() {} };
    }
    return ora(text).start();
  }

  async run(projectName, config) {
    const answers = config ?? (await this.prompts.getProjectConfig());
    const target = projectName === '.' ? '' : projectName;
    const projectPath = path.resolve(process.cwd(), target);
    return this.generate({ projectName: target, projectPath, ...answers });
  }

  /**
   * Build a project from a config object. No prompts, no process.exit, so tests
   * and other programs can drive it directly.
   * @param {object} config
   * @param {string} [config.projectName] name written into the generated package.json
   * @param {string} config.projectPath absolute path of the project to create
   * @param {string} [config.auth] auth template name, e.g. "jwt"
   * @param {string} [config.database] database template name, e.g. "prisma"
   * @param {string[]} [config.modules] module template names
   */
  async generate(config) {
    const { projectName = '', projectPath, auth, database } = config;
    const modules = config.modules ?? [];
    const result = {
      projectPath,
      applied: { auth: null, database: null, modules: [] },
      skipped: [],
      warnings: [],
    };

    if (this.quiet === false) {
      console.log(chalk.blue('✨ Creating a new SaaS application...'));
    }

    await fs.ensureDir(projectPath);
    await this.copyBaseTemplate(projectPath);

    if (auth) {
      if (await this.applyTemplate(projectPath, ['auth', auth], `${auth} authentication`)) {
        result.applied.auth = auth;
      } else {
        result.skipped.push(`auth/${auth}`);
      }
    }

    if (database) {
      if (await this.applyTemplate(projectPath, ['database', database], `${database} database`)) {
        result.applied.database = database;
      } else {
        result.skipped.push(`database/${database}`);
      }
    }

    for (const module of modules) {
      if (await this.applyTemplate(projectPath, ['modules', module], `${module} module`)) {
        result.applied.modules.push(module);
      } else {
        result.skipped.push(`modules/${module}`);
      }
    }

    await this.mergePackageJson(projectPath, { ...config, projectName });
    await this.mergeEnv(projectPath, result);

    result.warnings.push(...result.skipped.map((name) => `no template at ${name}, skipped`));

    if (this.quiet === false) {
      console.log(chalk.bgGreen.white('Project created successfully!'));
      this.showNextSteps(projectName);
    }
    return result;
  }

  async copyBaseTemplate(projectPath) {
    const spinner = this.spinner('Copying base express-ts template...');
    try {
      await this.copyTemplate(this.templatePath('base'), projectPath);
      spinner.succeed('Base template copied successfully!');
    } catch (error) {
      spinner.fail('Failed to copy base template');
      throw error;
    }
  }

  /** Copy one template over the project, meta files excluded. */
  async copyTemplate(from, to) {
    await fs.copy(from, to, {
      overwrite: true,
      filter: (src) => !META_FILES.has(path.basename(src)),
    });
  }

  /**
   * Copy templates/<parts> over the project and return whether it existed.
   * @returns {Promise<boolean>}
   */
  async applyTemplate(projectPath, parts, label) {
    const from = this.templatePath(...parts);
    const spinner = this.spinner(`Applying ${label}...`);
    if (!(await fs.pathExists(from))) {
      spinner.warn(`Template for ${label} not found, skipping...`);
      return false;
    }
    try {
      await this.copyTemplate(from, projectPath);
      spinner.succeed(`${label} applied successfully!`);
      return true;
    } catch (error) {
      spinner.fail(`Failed to apply ${label}`);
      throw error;
    }
  }

  async mergePackageJson(projectPath, config) {
    const spinner = this.spinner('Merging package.json configurations...');
    try {
      const packageJsonPath = path.join(projectPath, 'package.json');
      const packageJson = (await fs.pathExists(packageJsonPath))
        ? await fs.readJson(packageJsonPath)
        : {};

      if (config.projectName) {
        packageJson.name = config.projectName;
      }

      const order = [
        config.auth && `auth/${config.auth}`,
        config.database && `database/${config.database}`,
        ...(config.modules ?? []).map((module) => `modules/${module}`),
      ].filter(Boolean);

      for (const template of order) {
        await this.mergePackageAdditions(packageJson, template);
      }

      await fs.writeJson(packageJsonPath, packageJson, { spaces: 2 });
      spinner.succeed('package.json updated successfully!');
    } catch (error) {
      spinner.fail('Failed to update package.json');
      throw error;
    }
  }

  /** Merge dependencies, devDependencies and scripts from one template's package.additions.json. */
  async mergePackageAdditions(packageJson, template) {
    const additionsPath = this.templatePath(...template.split('/'), 'package.additions.json');
    if (!(await fs.pathExists(additionsPath))) {
      return;
    }
    const additions = await fs.readJson(additionsPath);
    for (const field of ['dependencies', 'devDependencies', 'scripts']) {
      if (additions[field]) {
        packageJson[field] = { ...packageJson[field], ...additions[field] };
      }
    }
  }

  /**
   * Append the env lines each applied template asks for to env.example, once per
   * variable, so the file reads as one ordered list of what the project needs.
   */
  async mergeEnv(projectPath, result) {
    const applied = [
      result.applied.auth && `auth/${result.applied.auth}`,
      result.applied.database && `database/${result.applied.database}`,
      ...result.applied.modules.map((module) => `modules/${module}`),
    ].filter(Boolean);

    const envPath = path.join(projectPath, 'env.example');
    let existing = (await fs.pathExists(envPath)) ? await fs.readFile(envPath, 'utf8') : '';
    const seen = new Set(
      existing
        .split('\n')
        .map((line) => line.split('=')[0].trim())
        .filter(Boolean)
    );

    const blocks = [];
    for (const template of applied) {
      const additionsPath = this.templatePath(...template.split('/'), 'env.additions');
      if (!(await fs.pathExists(additionsPath))) {
        continue;
      }
      const lines = (await fs.readFile(additionsPath, 'utf8')).split('\n');
      const kept = lines.filter((line) => {
        const key = line.split('=')[0].trim();
        if (!key || key.startsWith('#')) return true;
        if (seen.has(key)) return false;
        seen.add(key);
        return true;
      });
      const block = kept.join('\n').trim();
      if (block) blocks.push(block);
    }

    if (blocks.length === 0) {
      return;
    }
    existing = existing.trimEnd() + '\n\n' + blocks.join('\n\n') + '\n';
    await fs.writeFile(envPath, existing);
  }

  showNextSteps(projectName) {
    console.log(chalk.green('\n🎉 Project created successfully!'));
    console.log(chalk.cyan('\nNext steps:'));

    if (projectName) {
      console.log(chalk.white(`  cd ${projectName}`));
    }

    console.log(chalk.white('  npm install'));
    console.log(chalk.white('  npm run dev'));

    console.log(chalk.yellow("\n📝 Don't forget to:"));
    console.log(chalk.white('  • Set up your environment variables (.env)'));
    console.log(chalk.white('  • Configure your database connection'));
    console.log(chalk.white('  • Review the generated code and customize as needed'));

    console.log(chalk.magenta('\n✨ Happy coding!'));
  }
}

export default Generator;
