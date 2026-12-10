import { Request, Response, NextFunction } from "express";
import { getAuth } from "@clerk/express";

/**
 * Requires a signed-in Clerk user. clerkMiddleware() runs first and reads the
 * session from the request, so this only has to reject the request when no
 * user is on it. It puts the session on req.user so a handler reads the caller
 * from one place instead of calling getAuth again.
 */
const requireUser = (req: Request, res: Response, next: NextFunction) => {
  const { userId, sessionId, orgId } = getAuth(req);

  if (!userId) {
    return res.status(401).json({ message: "No session, authorization denied" });
  }

  req.user = {
    id: userId,
    sessionId: sessionId ?? undefined,
    orgId: orgId ?? undefined,
  };
  next();
};

export default requireUser;
