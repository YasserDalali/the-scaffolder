import chalk from "chalk";
import { auth } from "express-oauth2-jwt-bearer";

const missing = ["AUTH0_DOMAIN", "AUTH0_AUDIENCE"].filter((key) => !process.env[key]);
if (missing.length > 0) {
  console.error(chalk.bgRed.white("ERROR: "), chalk.red(`missing ${missing.join(", ")}`));
  process.exit(1);
}

// Checks the access token's signature against the tenant's JWKS, its issuer and
// its audience, then puts the claims on req.auth.
export const checkJwt = auth({
  audience: process.env.AUTH0_AUDIENCE,
  issuerBaseURL: process.env.AUTH0_ISSUER_BASE_URL ?? `https://${process.env.AUTH0_DOMAIN}/`,
});

export default checkJwt;
