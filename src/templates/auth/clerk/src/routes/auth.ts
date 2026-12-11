import { Router, Request, Response } from "express";
import { getAuth } from "@clerk/express";
import requireUser from "../middleware/auth";
import { clerkClient } from "../lib/clerk";

const authRouter = Router();

// Public. Tells a client whether the request carries a Clerk session, without
// asking Clerk's backend anything.
authRouter.get("/status", (req: Request, res: Response) => {
  const { userId } = getAuth(req);
  res.json({ signedIn: Boolean(userId), userId: userId ?? null });
});

// Protected. The caller's profile, read from Clerk with the secret key. This is
// the shape every protected route in the project follows.
authRouter.get("/me", requireUser, async (req: Request, res: Response) => {
  try {
    const user = await clerkClient.users.getUser(req.user!.id);
    res.json({
      id: user.id,
      email: user.primaryEmailAddress?.emailAddress ?? null,
      firstName: user.firstName,
      lastName: user.lastName,
      imageUrl: user.imageUrl,
    });
  } catch {
    res.status(502).json({ message: "Could not read the user from Clerk" });
  }
});

export default authRouter;
