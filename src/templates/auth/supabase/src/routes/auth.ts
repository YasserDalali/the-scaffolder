import { Router, Request, Response } from "express";
import authMiddleware from "../middleware/auth";

const authRouter = Router();

authRouter.get("/me", authMiddleware, (req: Request, res: Response) => {
  res.json({ user: req.user });
});

export default authRouter;
