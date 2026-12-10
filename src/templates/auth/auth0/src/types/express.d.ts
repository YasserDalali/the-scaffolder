import "express";

declare global {
  namespace Express {
    interface Request {
      /** Auth0 payload of the verified access token. */
      auth?: {
        payload?: Record<string, unknown>;
      };
    }
  }
}

export {};
