import { clerkClient } from "@clerk/express";

const missing = ["CLERK_PUBLISHABLE_KEY", "CLERK_SECRET_KEY"].filter(
  (key) => !process.env[key]
);

if (missing.length > 0) {
  throw new Error(
    `Clerk needs ${missing.join(", ")}. Copy both keys from the Clerk dashboard into .env`
  );
}

// The backend client, for the calls the middleware does not cover: reading a
// user, listing sessions, changing metadata. It holds the secret key, so it
// must never be sent to a browser.
export { clerkClient };
export default clerkClient;
