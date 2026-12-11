import Anthropic from "@anthropic-ai/sdk";

const apiKey = process.env.ANTHROPIC_API_KEY;

if (!apiKey) {
  throw new Error("ANTHROPIC_API_KEY must be set to use the Claude module");
}

const anthropic = new Anthropic({ apiKey });

// Cheaper first: claude-sonnet-5-5 answers most prompts for a fraction of the
// top model's price. Swap to "claude-opus-5-5" for the hardest work, or
// "claude-haiku-5-5" when latency and cost matter more than depth.
const DEFAULT_MODEL = "claude-sonnet-5-5";

type ClaudeRequest = {
  prompt: string;
  data?: unknown;
  model?: string;
  maxTokens?: number;
  system?: string;
};

/**
 * One request to Claude. Returns the reply text and the token usage, so a
 * caller can log what a feature costs instead of guessing.
 */
async function callClaude({
  prompt,
  data,
  model = DEFAULT_MODEL,
  maxTokens = 1024,
  system,
}: ClaudeRequest) {
  const content =
    data === undefined ? prompt : `${prompt}\n\nData:\n${JSON.stringify(data, null, 2)}`;

  const message = await anthropic.messages.create({
    model,
    max_tokens: maxTokens,
    ...(system ? { system } : {}),
    messages: [{ role: "user", content }],
  });

  const text = message.content
    .filter((block) => block.type === "text")
    .map((block) => block.text)
    .join("\n");

  return { text, model: message.model, stopReason: message.stop_reason, usage: message.usage };
}

export { callClaude, DEFAULT_MODEL };
export default callClaude;
