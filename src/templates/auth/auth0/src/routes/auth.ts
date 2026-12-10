import { Router, Request, Response } from "express";
import { checkJwt } from "../middleware/auth";

const authRouter = Router();

// The profile of the caller, read from the verified token. Auth0 signs the
// claims, so nothing here is taken from the request body.
authRouter.get("/me", checkJwt, (req: Request, res: Response) => {
  const payload = req.auth?.payload ?? {};
  res.json({
    sub: payload.sub,
    email: payload.email,
    permissions: payload.permissions ?? [],
  });
});

export default authRouter;
