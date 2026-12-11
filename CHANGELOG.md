# Changelog

Newest first. Versions before 1.4.0 shipped without a changelog; their notes are
the release commits.

## 1.4.0

Two new options, from pull requests #9 and #10.

### Added

- **Clerk as an auth option** (#9). A project generated with Clerk gets
  `@clerk/express` and `dotenv`, `clerkMiddleware()` mounted before the routes,
  a `requireUser` guard built on `getAuth()`, a public `GET /auth/status` and a
  protected `GET /auth/me`, a boot check that fails when either key is missing,
  `CLERK_PUBLISHABLE_KEY` and `CLERK_SECRET_KEY` in `env.example`, and
  `docs/auth/clerk.md` in the generated project.
- **Claude (Anthropic) as an AI module** (#10), next to Gemini; both can be
  ticked in the same run. The generated project gets `@anthropic-ai/sdk`, a typed
  `callClaude()` that returns the text and the token usage, `POST /claude`,
  `ANTHROPIC_API_KEY` in `env.example`, and `docs/ai/claude.md`.

### Changed

- The README sheets and the status card now say five auth layers, ten modules
  and 20 tests.
