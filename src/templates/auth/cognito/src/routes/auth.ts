import { Router, Request, Response } from "express";
import authMiddleware from "../middleware/auth";

const authRouter = Router();

authRouter.get("/me", authMiddleware, (req: Request, res: Response) => {
  const claims = req.user ?? {};
  res.json({
    sub: claims.sub,
    username: claims.username,
    scope: claims.scope,
  });
});

export default authRouter;
