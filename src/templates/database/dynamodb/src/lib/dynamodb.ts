import { DynamoDBClient, ListTablesCommand } from "@aws-sdk/client-dynamodb";
import { DynamoDBDocumentClient } from "@aws-sdk/lib-dynamodb";

const region = process.env.AWS_REGION;
if (!region) {
  throw new Error("AWS_REGION must be set");
}

const client = new DynamoDBClient({ region });

// The document client takes and returns plain objects, so callers never build
// AttributeValue maps by hand.
const db = DynamoDBDocumentClient.from(client, {
  marshallOptions: { removeUndefinedValues: true },
});

class DatabaseConnection {
  private isConnected = false;

  public async connect(): Promise<void> {
    if (this.isConnected) {
      return;
    }
    try {
      await client.send(new ListTablesCommand({ Limit: 1 }));
      this.isConnected = true;
      console.log("Connected to DynamoDB successfully");
    } catch (error) {
      this.isConnected = false;
      console.error("Failed to connect to DynamoDB:", error);
      throw error;
    }
  }

  public disconnect(): void {
    client.destroy();
    this.isConnected = false;
  }

  public isConnectedToDatabase(): boolean {
    return this.isConnected;
  }
}

export const connection = new DatabaseConnection();
export { db, client };
export default connection;
