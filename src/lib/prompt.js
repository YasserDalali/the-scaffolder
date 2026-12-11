import inquirer from 'inquirer';

/**
 * Every option the CLI offers, in the order it is asked. The value is the
 * template directory under src/templates/<kind>/<value>. Adding an option here
 * is the whole wiring: the generator finds the template by that name.
 */
export const CHOICES = {
  auth: [
    { name: 'JWT + Custom Auth', value: 'jwt' },
    { name: 'Auth0 Integration', value: 'auth0' },
    { name: 'AWS Cognito', value: 'cognito' },
    { name: 'Supabase Auth', value: 'supabase' },
    { name: 'Clerk', value: 'clerk' },
  ],
  database: [
    { name: 'PostgreSQL + Prisma', value: 'prisma' },
    { name: 'MongoDB + Mongoose', value: 'mongoose' },
    { name: 'DynamoDB', value: 'dynamodb' },
  ],
  modules: [
    { name: 'Swagger/OpenAPI docs', value: 'docs' },
    { name: 'Background jobs (BullMQ)', value: 'bullmq' },
    { name: 'AI integration (Gemini)', value: 'gemini-ai' },
    { name: 'AI integration (Claude)', value: 'claude' },
    { name: 'Email system (Resend)', value: 'mail' },
    { name: 'Payment processing (Stripe)', value: 'stripe' },
    { name: 'Real-time features (WebSocket)', value: 'websocket' },
    { name: 'File processing (OCR)', value: 'ocr' },
    { name: 'Analytics (Mixpanel)', value: 'analytics' },
    { name: 'Error tracking (Sentry)', value: 'sentry' },
  ],
};

class PromptsManager {
  async getProjectConfig() {
    return await inquirer.prompt([
      {
        type: 'list',
        name: 'auth',
        message:
          '╚═════════════════ AUTHENTICATION METHOD ══════════════════╝\nSelect authentication method:',
        choices: CHOICES.auth,
      },
      {
        type: 'list',
        name: 'database',
        message: '╚═════════════════ DATABASE SETUP ══════════════════╝\nChoose your database setup:',
        choices: CHOICES.database,
      },
      {
        type: 'checkbox',
        name: 'modules',
        message: '╚═════════════════ ADDITIONAL MODULES ══════════════════╝\nSelect additional modules:',
        pageSize: 11,
        choices: CHOICES.modules,
      },
    ]);
  }
}

export default PromptsManager;
