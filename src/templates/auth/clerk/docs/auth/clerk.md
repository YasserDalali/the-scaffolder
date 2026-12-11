# Clerk auth

This project authenticates with Clerk. Clerk holds the users and the sessions;
the API only verifies them.

## Fill these in

Both keys are in the Clerk dashboard under **API keys**
(https://dashboard.clerk.com/~/api-keys). Put them in `.env`, which
`src/app.ts` loads with `dotenv`:

```
CLERK_PUBLISHABLE_KEY=pk_test_...
CLERK_SECRET_KEY=sk_test_...
```

The project reads them in `src/lib/clerk.ts` and refuses to start when either is
missing, so a missing key fails at boot instead of at the first request.

## How it is wired

- `src/app.ts` mounts `clerkMiddleware()` before the routes. It reads the
  session JWT from the `Authorization` header or the session cookies and puts
  the result on the request.
- `src/middleware/auth.ts` exports `requireUser`, which calls `getAuth(req)`
  and answers 401 when there is no `userId`.
- `src/routes/auth.ts` has the two examples: `GET /auth/status` is public and
  reports whether the request carries a session, `GET /auth/me` is protected and
  reads the caller's profile from Clerk.

## Try it

Sign a user in from the Clerk frontend (or the Clerk dashboard's test users),
then send the session token as a bearer token:

```
curl http://localhost:3000/auth/status
curl -H "Authorization: Bearer <session token>" http://localhost:3000/auth/me
```

`GET /auth/status` answers `{ "signedIn": false }` without a token, which is the
quickest way to see the middleware working.

## Notes

- `requireAuth()` still exists in `@clerk/express` 2.x but is deprecated in
  favour of `clerkMiddleware()` plus `getAuth()`, which is what this template
  uses.
- Webhooks (user created, deleted, and so on) are not wired here. Clerk signs
  them with svix and the route needs the raw body, so mount it before
  `express.json()` if you add one.
