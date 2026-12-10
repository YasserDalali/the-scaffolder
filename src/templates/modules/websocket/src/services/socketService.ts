import type { Server } from "http";
import { WebSocketServer, WebSocket } from "ws";

type Client = WebSocket & { room?: string; alive?: boolean };

/**
 * Rooms over one WebSocket server attached to the Express HTTP server.
 * Usage:
 *   const server = app.listen(3000);
 *   const socket = new SocketService(server);
 *   socket.broadcast("jobs", { type: "job.done", id: 42 });
 */
class SocketService {
  private wss: WebSocketServer;
  private heartbeat: NodeJS.Timeout;

  constructor(server: Server, path = "/ws") {
    this.wss = new WebSocketServer({ server, path });

    this.wss.on("connection", (socket: Client) => {
      socket.alive = true;
      socket.on("pong", () => {
        socket.alive = true;
      });

      socket.on("message", (raw) => {
        let message: { type?: string; room?: string; data?: unknown };
        try {
          message = JSON.parse(raw.toString());
        } catch {
          socket.send(JSON.stringify({ type: "error", message: "expected JSON" }));
          return;
        }

        if (message.type === "join" && message.room) {
          socket.room = message.room;
          socket.send(JSON.stringify({ type: "joined", room: message.room }));
        }
      });
    });

    // Drop sockets that stopped answering, so a dead client never holds a room.
    this.heartbeat = setInterval(() => {
      for (const socket of this.wss.clients as Set<Client>) {
        if (socket.alive === false) {
          socket.terminate();
          continue;
        }
        socket.alive = false;
        socket.ping();
      }
    }, 30_000);
  }

  /** Send to every open socket in a room. */
  broadcast(room: string, payload: unknown): number {
    const data = JSON.stringify(payload);
    let sent = 0;
    for (const socket of this.wss.clients as Set<Client>) {
      if (socket.room === room && socket.readyState === WebSocket.OPEN) {
        socket.send(data);
        sent += 1;
      }
    }
    return sent;
  }

  /** Send to every open socket. */
  broadcastAll(payload: unknown): number {
    const data = JSON.stringify(payload);
    let sent = 0;
    for (const socket of this.wss.clients as Set<Client>) {
      if (socket.readyState === WebSocket.OPEN) {
        socket.send(data);
        sent += 1;
      }
    }
    return sent;
  }

  get clientCount(): number {
    return this.wss.clients.size;
  }

  close(): Promise<void> {
    clearInterval(this.heartbeat);
    return new Promise((resolve) => this.wss.close(() => resolve()));
  }
}

export default SocketService;
