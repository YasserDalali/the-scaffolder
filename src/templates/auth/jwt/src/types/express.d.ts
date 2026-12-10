import "express";
import type { JwtPayload } from "jsonwebtoken";

declare global {
  namespace Express {
    interface Request {
      /** Claims of the verified JWT, set by the auth middleware. */
      user?: JwtPayload | string;
    }
  }
}

export {};
