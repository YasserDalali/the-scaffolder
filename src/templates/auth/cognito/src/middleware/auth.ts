import chalk from "chalk";
import { CognitoJwtVerifier } from "aws-jwt-verify";
import { Request, Response, NextFunction } from "express";

const missing = ["COGNITO_USER_POOL_ID", "COGNITO_CLIENT_ID", "COGNITO_REGION"].filter(
  (key) => !process.env[key]
);
if (missing.length > 0) {
  console.error(chalk.bgRed.white("ERROR: "), chalk.red(`missing ${missing.join(", ")}`));
  process.exit(1);
}

// Verifies the access token locally against the user pool's keys. No round trip
// to Cognito per request, and the claims are checked for this client id.
const verifier = CognitoJwtVerifier.create({
  userPoolId: process.env.COGNITO_USER_POOL_ID as string,
  tokenUse: "access",
  clientId: process.env.COGNITO_CLIENT_ID as string,
});

const authMiddleware = async (req: Request, res: Response, next: NextFunction) => {
  const token = req.headers.authorization?.replace("Bearer ", "");
  if (!token) {
    return res.status(401).json({ message: "No token, authorization denied" });
  }

  try {
    req.user = await verifier.verify(token);
    next();
  } catch {
    res.status(401).json({ message: "Token is not valid" });
  }
};

export default authMiddleware;
