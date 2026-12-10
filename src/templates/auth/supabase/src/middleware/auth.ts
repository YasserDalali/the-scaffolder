import { Request, Response, NextFunction } from "express";
import supabase from "../lib/supabase";

const authMiddleware = async (req: Request, res: Response, next: NextFunction) => {
  const token = req.headers.authorization?.replace("Bearer ", "");
  if (!token) {
    return res.status(401).json({ message: "No token, authorization denied" });
  }

  const { data, error } = await supabase.auth.getUser(token);
  if (error || !data.user) {
    return res.status(401).json({ message: "Token is not valid" });
  }

  req.user = { id: data.user.id, email: data.user.email, role: data.user.role };
  next();
};

export default authMiddleware;
