import "dotenv/config";
import express from "express";
import cookieParser from "cookie-parser";
import logger from "morgan";
import { clerkMiddleware } from "@clerk/express";
import usersRouter from "./routes/users";
import authRouter from "./routes/auth";
import chalk from "chalk";
import arcjetMiddleware from "./middleware/arcjet";

const app = express();

//? Middlewares
app.use(logger("dev"));
app.use(express.json());
app.use(express.urlencoded({ extended: false }));
app.use(cookieParser());
// Clerk reads the session from the request headers or cookies and puts it on
// the request. It has to run before any route that calls getAuth().
app.use(clerkMiddleware());
app.use(arcjetMiddleware());
//? Routes
app.use("/auth", authRouter);
app.use("/users", usersRouter);

app.listen(3000, () => {
  console.log(chalk.bgGreen.white.bold("Server is running on port 3000"));
});

export default app;
