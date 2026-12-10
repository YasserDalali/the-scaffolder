import { PutCommand, GetCommand, ScanCommand, DeleteCommand } from "@aws-sdk/lib-dynamodb";
import { db } from "../lib/dynamodb";

const tableName = process.env.USERS_TABLE ?? "users";

export interface User {
  id: string;
  email: string;
  name?: string;
  createdAt: string;
}

class UserModel {
  static async create(user: User): Promise<User> {
    await db.send(new PutCommand({ TableName: tableName, Item: user }));
    return user;
  }

  static async findById(id: string): Promise<User | undefined> {
    const { Item } = await db.send(new GetCommand({ TableName: tableName, Key: { id } }));
    return Item as User | undefined;
  }

  static async list(limit = 50): Promise<User[]> {
    const { Items } = await db.send(new ScanCommand({ TableName: tableName, Limit: limit }));
    return (Items ?? []) as User[];
  }

  static async remove(id: string): Promise<void> {
    await db.send(new DeleteCommand({ TableName: tableName, Key: { id } }));
  }
}

export default UserModel;
