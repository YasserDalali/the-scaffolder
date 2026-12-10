import { Request, Response, NextFunction } from "express";
import * as Sentry from "@sentry/node";

// Last middleware, after the routes: app.use(errorHandler);
const errorHandler = (err: unknown, req: Request, res: Response, _next: NextFunction) => {
  Sentry.captureException(err, { extra: { path: req.path, method: req.method } });
  const status = (err as { status?: number }).status ?? 500;
  res.status(status).json({
    message: status === 500 ? "Internal server error" : (err as Error).message,
  });
};

export default errorHandler;
