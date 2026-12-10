import "express";

declare global {
  namespace Express {
    interface Request {
      /** Claims of the verified Cognito access token. */
      user?: Record<string, unknown>;
    }
  }
}

export {};
