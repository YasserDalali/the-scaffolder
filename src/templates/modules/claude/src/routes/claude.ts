import { Router, Request, Response } from "express";
import callClaude from "../services/claude";

const claudeRouter = Router();

// POST /ai/claude   { "prompt": "summarise this", "data": { ... } }
// Mount it in src/app.ts:  app.use("/ai", claudeRouter)
claudeRouter.post("/claude", async (req: Request, res: Response) => {
  const { prompt, data, system } = req.body ?? {};

  if (typeof prompt !== "string" || prompt.trim() === "") {
    return res.status(400).json({ message: "prompt is required" });
  }

  try {
    const result = await callClaude({ prompt, data, system });
    res.json(result);
  } catch (error) {
    res.status(502).json({
      message: "Claude did not answer",
      detail: error instanceof Error ? error.message : "unknown error",
    });
  }
});

export default claudeRouter;
