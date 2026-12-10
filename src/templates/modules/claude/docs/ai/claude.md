# Claude

Calls Anthropic's API through the official SDK (`@anthropic-ai/sdk`). The Gemini
module next to it does the same job with Google's models; both can be installed
at once and used side by side.

## Fill this in

Create a key at https://console.anthropic.com/settings/keys and put it in `.env`:

```
ANTHROPIC_API_KEY=sk-ant-...
```

`src/services/claude.ts` refuses to load without it, so a missing key is a boot
error instead of a failed request later.

## Mount the example endpoint

`src/routes/claude.ts` holds one route. Add the mount to `src/app.ts`, next to
the other routers:

```ts
import claudeRouter from "./routes/claude";
app.use("/ai", claudeRouter);
```

Then:

```
curl -X POST http://localhost:3000/ai/claude \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Summarise this user in one sentence","data":{"name":"Yasser","role":"engineer"}}'
```

It answers `{ text, model, stopReason, usage }`. `usage` carries the input and
output token counts, which is what you bill against.

## Using it from your own code

```ts
import callClaude from "../services/claude";

const { text } = await callClaude({ prompt: "Write a release note", data: changelog });
```

Every call takes `model`, `maxTokens` and `system` overrides. The default model
is `claude-sonnet-5-5`; `claude-opus-5-5` is Anthropic's recommended default for
the hardest work, and `claude-haiku-5-5` is the cheap fast one.

## Notes

- Prompts and responses are not stored anywhere by this module. Log what you
  need deliberately, and keep personal data out of prompts you log.
- Errors from Anthropic (rate limits, bad key, overloaded model) come back as a
  502 with the SDK's message in `detail`, so a client can tell a bad request
  from an upstream failure.
