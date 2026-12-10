import express from "express";
import { Queue } from "bullmq";
import { createBullBoard } from "@bull-board/api";
import { BullMQAdapter } from "@bull-board/api/bullMQAdapter";
import { ExpressAdapter } from "@bull-board/express";

// The board keeps its own handles to the queues the app already uses: a Queue
// is just a name and a Redis connection, so nothing is duplicated in Redis.
const connection = {
  host: process.env.REDIS_HOST ?? "localhost",
  port: Number(process.env.REDIS_PORT ?? 6379),
  password: process.env.REDIS_PASSWORD || undefined,
};

const serverAdapter = new ExpressAdapter();
serverAdapter.setBasePath("/admin/queues");

createBullBoard({
  queues: [
    new BullMQAdapter(new Queue("email", { connection })),
    new BullMQAdapter(new Queue("data-processing", { connection })),
  ],
  serverAdapter,
});

const app = express();
app.use("/admin/queues", serverAdapter.getRouter());

const port = Number(process.env.DASHBOARD_PORT ?? 3001);
app.listen(port, () => {
  console.log(`BullMQ dashboard on http://localhost:${port}/admin/queues`);
});
