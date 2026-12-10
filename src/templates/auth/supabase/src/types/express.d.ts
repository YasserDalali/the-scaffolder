import "express";

declare global {
  namespace Express {
    interface Request {
      /** The user Supabase returned for the bearer token. */
      user?: {
        id: string;
        email?: string;
        role?: string;
      };
    }
  }
}

export {};
