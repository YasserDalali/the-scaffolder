import express from "express";
import swaggerUi from "swagger-ui-express";
import { specs, swaggerUiOptions } from "../config/swagger";

const docsRouter = express.Router();

docsRouter.use("/", swaggerUi.serve, swaggerUi.setup(specs, swaggerUiOptions));

export default docsRouter;
