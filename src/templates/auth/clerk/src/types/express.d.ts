import "express";

declare global {
  namespace Express {
    interface Request {
      /** The Clerk session the middleware accepted for this request. */
      user?: {
        id: string;
        sessionId?: string;
        orgId?: string;
      };
    }
  }
}

export {};
