# RuneRoute: AI-Powered Story Quest Builder

RuneRoute generates fresh, ready-to-run story quests from a **theme** and a **challenge tier (1-5)**.
It's built for narrative designers and game masters who need many varied quests without writing each one by hand.

- **REST API** (FastAPI): generate a quest, list the last 5, discover the valid options
- **Pluggable generators** behind one interface:
  - `template` (default): a procedural engine. It's offline, free, instant and guarantees unique quests
  - `gemini` / `openai` / `claude` (optional): an LLM writes the quest through structured outputs and falls back to `template` on any failure
- **Strict, friendly validation** with one consistent error format
- **Web UI** at `/` and interactive API docs at `/docs`
- **206 automated tests, 99% line coverage**

---

## Quick start

Requires Python 3.10+.

```bash
python -m venv .venv
# Windows:      .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -r requirements-dev.txt     # or requirements.txt for runtime only

uvicorn runeroute.main:app --reload
```

Open:
- **http://127.0.0.1:8000/**: web UI
- **http://127.0.0.1:8000/docs**: Swagger UI where you can try every endpoint

Run the tests:

```bash
pytest                                   # all tests
pytest --cov=runeroute --cov-report=term-missing
```

---

## API

| Method | Path | Purpose | Success |
|---|---|---|---|
| `POST` | `/generate-quest` | Generate a quest from `{theme, difficulty}` and store it | `200` + quest |
| `GET` | `/last-quests?limit=5` | JSON list of the most recent quests, newest first (`limit` 1-5, default 5) | `200` |
| `GET` | `/options` | Valid themes and difficulty tiers | `200` |
| `GET` | `/health` | Liveness check and which generator is active | `200` |

Invalid input always returns **`400`** with a message that starts with `Invalid input.`

**Themes:** `forest`, `haunted`, `desert`, `coastal`, `frozen`. Matching ignores case and surrounding whitespace.
**Difficulty:** whole number `1`-`5` (Novice, Adept, Veteran, Heroic, Legendary). A digit string such as `"3"` is also accepted, which helps HTML forms.

### Generate a quest

```bash
curl -X POST http://127.0.0.1:8000/generate-quest \
  -H "Content-Type: application/json" \
  -d '{"theme": "forest", "difficulty": 3}'
```

PowerShell:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/generate-quest `
  -ContentType "application/json" -Body '{"theme": "forest", "difficulty": 3}'
```

Response `200 OK`:

```json
{
  "id": "5b0d4c1e9f2a4e8b8d7f1a2c3e4b5d6f",
  "theme": "forest",
  "difficulty": 3,
  "difficulty_label": "Veteran",
  "title": "The Thorned Grove",
  "description": "An elven ranger nursing a poisoned wound asks the party to cleanse a spreading blight along the overgrown King's Old Road. Standing in the way is a battle-hardened treant driven mad by rot. The fate of a region hangs in the balance. But nothing is simple: a sudden wildfire threatens to cut off the way out; and one of the missing is not what they appear to be. At the climax, the party must defeat the dragon: an ancient moss-scaled wyrm coiled around the oldest tree. This Veteran quest features level 3 challenges.",
  "objectives": [
    "Travel along the overgrown King's Old Road.",
    "Confront a battle-hardened treant driven mad by rot.",
    "Overcome the complication: a sudden wildfire threatens to cut off the way out.",
    "Overcome the complication: one of the missing is not what they appear to be.",
    "Defeat the dragon: an ancient moss-scaled wyrm coiled around the oldest tree.",
    "Cleanse a spreading blight."
  ],
  "reward": "A rare enchanted weapon and a noble's favour.",
  "recommended_party_level": "7-10",
  "estimated_duration": "2-3 sessions",
  "source": "template",
  "created_at": "2026-12-16T17:45:12.103Z"
}
```

Every description states its **"level N challenges"**. From tier 3 up, every quest also climaxes with a themed dragon the party must **"defeat the dragon"**.

### Last 5 quests

```bash
curl http://127.0.0.1:8000/last-quests
```

A plain JSON list, newest first:

```json
[ { "...newest quest..." }, { "..." }, { "..." }, { "..." }, { "...5th newest..." } ]
```

### Errors

Every error, whether it's a validation failure, malformed JSON, an unknown route or an unexpected crash, uses the same shape. Clients only need to handle one format:

```bash
curl -X POST http://127.0.0.1:8000/generate-quest -H "Content-Type: application/json" \
  -d '{"theme": "unknown", "difficulty": 6}'
```

`400 Bad Request`:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Invalid input. Unknown theme 'unknown'. Choose one of: forest, haunted, desert, coastal, frozen. Difficulty 6 is out of range. Use a whole number between 1 and 5.",
    "fields": {
      "theme": "Unknown theme 'unknown'. Choose one of: forest, haunted, desert, coastal, frozen.",
      "difficulty": "Difficulty 6 is out of range. Use a whole number between 1 and 5."
    }
  }
}
```

An empty request such as `{"theme": "", "difficulty": ""}` returns `400` with `"message": "Invalid input. Both theme and difficulty are required."`

| Input | Result |
|---|---|
| missing / `null` / `""` / whitespace theme | `400`: "Theme is required" |
| unknown theme (`"unknown"`) | `400`: "Unknown theme 'unknown'. Choose one of: ..." (long input is truncated in the message) |
| non-string theme (`7`, `[...]`) | `400`: "Theme must be text" |
| missing / `null` / `""` difficulty | `400`: "Difficulty is required" |
| `0`, `6`, `-1` | `400`: "Difficulty N is out of range" |
| `2.5`, `3.0`, `"hard"`, `true` | `400`: "Difficulty must be a whole number" (`true` is never treated as `1`) |
| both fields empty or missing | `400`: "Both theme and difficulty are required." |
| both fields invalid | `400` with **both** fields reported at once |
| no body, malformed JSON, or a JSON array/string body | `400` with `fields.body` and an example of a valid body |
| `limit` outside 1-5 on `/last-quests` | `400` |
| unknown route / wrong method | `404` / `405` in the same shape |
| unexpected server error | `500` with a generic message; details are logged and never returned |

---

## Configuration

All settings are optional. Put them in a `.env` file in the project folder (copy `.env.example`; `.env` is git-ignored), or set them as environment variables. Real environment variables take precedence over `.env`.

| Variable | Default | Meaning |
|---|---|---|
| `RUNEROUTE_GENERATOR` | `template` | `template`, `gemini`, `openai` or `claude` (`llm` still works as an alias for `claude`) |
| `GEMINI_API_KEY` | none | Needed for `gemini`. Read directly by Google's SDK |
| `RUNEROUTE_GEMINI_MODEL` | `gemini-flash-latest` | Gemini model; the default alias always points at Google's current Flash model |
| `OPENAI_API_KEY` | none | Needed for `openai`. Read directly by the OpenAI SDK |
| `RUNEROUTE_OPENAI_MODEL` | `gpt-5.6-luna` | OpenAI model; set it to any model your account can use |
| `ANTHROPIC_API_KEY` | none | Needed for `claude`. Read directly by the Anthropic SDK |
| `RUNEROUTE_CLAUDE_MODEL` | `claude-opus-5-5` | Claude model (`RUNEROUTE_LLM_MODEL` is still accepted) |
| `RUNEROUTE_HISTORY_CAPACITY` | `100` | Quests kept in memory (min 5) |

Invalid values (for example `RUNEROUTE_GENERATOR=gpt`) log a warning and fall back to the default instead of crashing at startup.

### AI mode (Gemini, OpenAI or Claude)

1. Get a key from one provider:
   - **Gemini:** [Google AI Studio](https://aistudio.google.com). It has a rate-limited free tier at the time of writing.
   - **OpenAI:** [OpenAI Platform](https://platform.openai.com/api-keys). Prepaid credits.
   - **Claude:** [Anthropic Console](https://console.anthropic.com). Prepaid credits.
2. Create `.env` in the project folder, using the matching key variable:

   ```ini
   RUNEROUTE_GENERATOR=gemini          # or openai / claude
   GEMINI_API_KEY=your-key-here        # or OPENAI_API_KEY / ANTHROPIC_API_KEY
   ```

3. Run `uvicorn runeroute.main:app` as usual.

`GET /health` reports the active generator, and each quest's `source` field (and the tag in the web UI) shows who wrote it: `gemini`, `openai`, `claude`, or `template` if the AI call failed and the fallback was used. The server log explains any fallback, for example a missing key or exhausted quota.

---

## Architecture

```
            HTTP                       ┌──────────────── runeroute/ ────────────────┐
 Browser UI ─────┐                     │                                            │
 curl / client ──┼──► api.py (routes) ─┼─► schemas.py ──► validation.py             │
                 │        │            │   (request shape)  (pure rules, reused)    │
                 │        │            │                                            │
                 │        ├──► QuestGenerator (Protocol, generators/base.py)        │
                 │        │      ├── TemplateQuestGenerator  ◄── content.py         │
                 │        │      └── BaseLLMQuestGenerator (llm_base.py)            │
                 │        │            ├── ClaudeQuestGenerator ──► Claude API      │
                 │        │            ├── GeminiQuestGenerator ──► Gemini API      │
                 │        │            ├── OpenAIQuestGenerator ──► OpenAI API      │
                 │        │            └─ on any failure ─► TemplateQuestGenerator  │
                 │        └──► QuestStore (bounded deque, thread-safe)              │
                 │                                                                  │
                 └── errors.py: one {error:{code,message,fields}} shape for all     │
                     main.py: reads Settings (config.py), wires everything          │
                                       └────────────────────────────────────────────┘
```

| Module | Responsibility |
|---|---|
| `domain.py` | `Theme` enum, difficulty tiers (how 1-5 maps to threat, stakes, complications and reward), and the `Quest` model |
| `validation.py` | Framework-free validators that raise `QuestValidationError(field, message)` |
| `generators/template.py` | Procedural generation with a uniqueness guarantee |
| `generators/content.py` | Hand-written story fragments for each theme |
| `generators/llm_base.py` | Everything the LLM providers share: prompt, validation, required phrasing, recent-title tracking, fallback |
| `generators/claude.py` / `gemini.py` / `openai_gen.py` | One method each: send the prompt to that provider and return a schema-checked draft (`openai_gen` avoids shadowing the `openai` package) |
| `store.py` | In-memory history; `recent(limit)` returns newest first |
| `schemas.py` / `errors.py` | HTTP shapes and error translation |
| `api.py` | `create_app(generator, store)`: an app factory with injected dependencies |
| `main.py` | Production wiring (`uvicorn runeroute.main:app`) |

### How a template quest is built

1. Validate and normalise the input (`"  Forest "` becomes `Theme.FOREST`).
2. Look up the tier. Difficulty sets the antagonist's threat adjective, the stakes sentence, the **number of complications (0-4)**, whether there's a **dragon climax** (tier 3 and up), the reward, the party level and the duration.
3. Randomly pick one giver, objective, location, antagonist and title adjective/noun from the theme's pools, plus *k* complications.
4. Treat that tuple of indices as a **fingerprint**. If it was already issued, pick again (bounded retries).
5. Render the fragments into fixed sentence shapes: description, ordered objectives, reward. The description always ends with "This &lt;Tier&gt; quest features level N challenges." From tier 3 it also includes "At the climax, the party must defeat the dragon: &lt;themed dragon&gt;."

Each theme has 6 options per pool and 7 complications. That gives 6⁴ × 36 titles × C(7, k) combinations, which is tens of thousands to over a million per theme and tier, so retries are rare.

---

## Design decisions & trade-offs

- **Where the AI is.** With `RUNEROUTE_GENERATOR=gemini` or `claude`, the model writes each quest from a structured prompt: setting, tier, threat, stakes, number of complications, reward scale, and the recent titles to avoid. The required phrases ("level N challenges" and, from tier 3, "defeat the dragon") are requested in the prompt and appended in code if the model leaves them out, so every generator meets the same contract.
- **Provider-agnostic LLM layer.** `BaseLLMQuestGenerator` holds everything the providers share. Claude, Gemini and OpenAI each implement one method, `_request_draft(prompt)`, plus a list of which SDK errors count as "fall back". Adding a provider is one small class, as the OpenAI addition shows (about 60 lines). Switching provider is a config change.
- **Procedural default, LLM optional.** The brief asks for unique quests, quickly. Templates are instant, free, deterministic in tests and can't fail. An LLM writes richer prose but adds cost, latency and new ways to fail. Both are available behind the same `QuestGenerator` protocol, chosen by configuration, and the LLM generator wraps the template one as a fallback. That way the endpoint stays up even if the AI provider is down or the key is missing.
- **Uniqueness is guaranteed, not just likely.** The template generator remembers the fingerprints it has issued and re-rolls on collision. The LLM generator feeds recent titles back into the prompt. Every quest also gets a UUID.
- **Validation in one place.** The rules live in plain functions used by both the API and the generators. A direct library call is protected the same way as an HTTP call.
- **Request fields typed `Any` on purpose.** If Pydantic type-checked them first, users would see generic messages such as "Input should be a valid integer". Letting every value reach our validators gives one friendly, consistent message per field and reports all field errors at once.
- **`400` for invalid input, `200` for generation.** The brief specifies `400` for bad input. `POST /generate-quest` is an RPC-style action rather than a REST resource with its own URL, so it returns `200` instead of `201`.
- **"Required" vs "invalid".** Each validation error is tagged as *required* (missing or blank) or *invalid* (present but wrong). That lets an empty form get one clear message, "Both theme and difficulty are required.", instead of two separate ones.
- **`bool` is rejected as a difficulty.** In Python `True == 1`, so a naive `int` check would accept `{"difficulty": true}`.
- **Bounded history.** The brief asks for a simple list. A `deque(maxlen=N)` behaves like one but can't grow without limit on a long-running server. It's guarded by a lock because FastAPI runs sync endpoints in a thread pool. The trade-off is that history is lost on restart, which is acceptable for this scope. A database store only has to implement `add` and `recent`.
- **Sync endpoints.** The LLM call is blocking I/O. A sync `def` handler runs in FastAPI's worker threads, so it doesn't block the event loop, and the code stays simpler than full async.
- **Structured outputs for the LLM.** Every provider is given the same Pydantic schema (`QuestDraft`): Claude through `messages.parse`, Gemini through JSON mode with `response_schema`, and OpenAI through `responses.parse` with `text_format`. That means no regex parsing of free text. Refusals, safety blocks, truncation, invalid JSON and blank fields are still checked and lead to the fallback.
- **Secrets.** API keys are read by each provider's SDK from the environment, or from `.env`, which is loaded into the environment at startup. They never pass through app code, logs or responses. `.env` is git-ignored and only `.env.example`, with empty values, is committed.
- **No leaked internals.** A catch-all handler turns unexpected exceptions into a generic `500` and logs the stack trace on the server. Unknown theme values are truncated before they're echoed back.
- **UI safety.** The page renders server data only through `textContent`, never `innerHTML`. The UI also doesn't duplicate validation: it sends what the user picked and shows the API's messages, so there's a single source of truth.

### Out of scope / future work

- Persistent storage (SQLite or Postgres) and per-user history
- Authentication and rate limiting, which matter most before exposing an AI mode publicly because each request uses paid or rate-limited quota
- Async provider clients and streaming quest text into the UI
- Seeding a quest by ID so the exact same quest can be regenerated

---

## Testing

| File | Covers |
|---|---|
| `tests/test_validation.py` | Every accepted and rejected theme and difficulty, message wording, truncation |
| `tests/test_template_generator.py` | All 25 theme × tier combinations, difficulty scaling, "level N challenges" and dragon-climax phrasing (including the brief's forest/3 check), 300-quest uniqueness, determinism, exhausted-retry safety |
| `tests/test_store.py` | Last-5 ordering, limits, eviction, concurrent writes |
| `tests/test_api.py` | Each of the brief's acceptance checks verbatim, endpoints and status codes, every edge case in the error table, the 500 handler not leaking internals |
| `tests/test_claude_generator.py` | Prompt contents and required phrasing; fallback on connection/429/5xx/credential errors, refusal, truncation, empty output |
| `tests/test_gemini_generator.py` | JSON-schema request, raw-JSON parsing; fallback on 429/503/network errors, blocked prompts, safety stops, truncation, bad JSON, missing key |
| `tests/test_openai_generator.py` | Structured-output request; fallback on connection/429/404/500 errors, incomplete responses, refusals, blank fields, missing key |
| `tests/test_llm_prompt.py` | Prompt contents (theme tone, tier, quest type, required phrases and their reason), recent-title avoidance, schema field descriptions, quest-type variety with no back-to-back repeats |
| `tests/test_main.py` / `test_dotenv.py` | Settings parsing, generator wiring, `.env` loading and precedence |

The provider tests use fake clients, so no network, key or cost is needed.

CI runs the suite on every push (`.github/workflows/tests.yml`).

## AI Usage

### Approach

I used AI as a collaborative engineering tool to accelerate development, explore alternative solutions, and improve code quality while retaining ownership of architectural decisions and implementation.

### Tools and Usage

| Tool | Purpose | Human Validation |
|---|---|---|
| Claude | Requirement analysis and architectural exploration | Evaluated trade-offs and selected solutions aligned with project constraints |
| Claude | Implementation assistance and debugging | Reviewed generated code and verified correctness |
| Claude | Edge-case identification and test generation | Validated test scenarios against expected application behavior |
| Claude | Code review and documentation | Evaluated suggestions for maintainability, accuracy, and relevance |

### Validation and Refinement

AI-generated suggestions were treated as proposals rather than authoritative solutions. I reviewed them for:

- Correctness and alignment with requirements
- Unnecessary complexity and overengineering
- Error handling and edge cases
- Security and performance implications
- Readability and maintainability

### Ownership

AI accelerated the development process, but the final technical decisions, validation, and responsibility for the submitted implementation remain mine.

## Project structure

```
runeroute/
  api.py  config.py  domain.py  errors.py  main.py  schemas.py  store.py  validation.py
  generators/  base.py  content.py  template.py  llm_base.py  claude.py  gemini.py  openai_gen.py
  static/index.html
tests/
requirements.txt  requirements-llm.txt  requirements-dev.txt  .env.example
```
