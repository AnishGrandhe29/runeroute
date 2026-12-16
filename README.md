# RuneRoute: AI-Powered Story Quest Builder

RuneRoute generates fresh, ready-to-run story quests from a **theme** and a **challenge tier (1-5)**.
It's built for narrative designers and game masters who need many varied quests without writing each one by hand.

- **REST API** (FastAPI): generate a quest, list the last 5, discover the valid options
- **Two generators** behind one interface:
  - `template` (default): a procedural engine. It's offline, free, instant and guarantees unique quests
  - `llm` (optional): Claude writes the quest through structured outputs and falls back to `template` on any failure
- **Strict, friendly validation** with one consistent error format
- **Web UI** at `/` and interactive API docs at `/docs`
- **125 automated tests, 99% line coverage**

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
| `POST` | `/api/quests` | Generate a quest from `{theme, difficulty}` and store it | `201` + quest |
| `GET` | `/api/quests/recent?limit=5` | Most recent quests, newest first (`limit` 1-5, default 5) | `200` |
| `GET` | `/api/options` | Valid themes and difficulty tiers | `200` |
| `GET` | `/api/health` | Liveness check and which generator is active | `200` |

**Themes:** `forest`, `haunted`, `desert`, `coastal`, `frozen`. Matching ignores case and surrounding whitespace.
**Difficulty:** whole number `1`-`5` (Novice, Adept, Veteran, Heroic, Legendary). A digit string such as `"3"` is also accepted, which helps HTML forms.

### Generate a quest

```bash
curl -X POST http://127.0.0.1:8000/api/quests \
  -H "Content-Type: application/json" \
  -d '{"theme": "haunted", "difficulty": 4}'
```

PowerShell:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/quests `
  -ContentType "application/json" -Body '{"theme": "haunted", "difficulty": 4}'
```

Response `201 Created`:

```json
{
  "id": "e34790da49a1452796b1ca83b1f9c4d1",
  "theme": "haunted",
  "difficulty": 4,
  "difficulty_label": "Heroic",
  "title": "The Restless Manor",
  "description": "A disgraced exorcist seeking redemption asks the party to destroy a heart that still beats under the floorboards among the leaning stones of Gallows Hill. Standing in the way is a dreaded, well-guarded banshee whose wail stops hearts. A kingdom's survival depends on the outcome. But nothing is simple: ...",
  "objectives": ["Travel among the leaning stones of Gallows Hill.", "Confront a dreaded, well-guarded banshee whose wail stops hearts.", "Overcome the complication: ...", "Destroy a heart that still beats under the floorboards."],
  "reward": "A hoard of gold, a title of nobility and an artefact of power.",
  "recommended_party_level": "11-15",
  "estimated_duration": "3-5 sessions",
  "source": "template",
  "created_at": "2026-12-16T17:45:12.103Z"
}
```

### Last 5 quests

```bash
curl http://127.0.0.1:8000/api/quests/recent
```

```json
{ "count": 2, "quests": [ { "...newest..." }, { "...older..." } ] }
```

### Errors

Every error, whether it's a validation failure, malformed JSON, an unknown route or an unexpected crash, uses the same shape. Clients only need to handle one format:

```bash
curl -X POST http://127.0.0.1:8000/api/quests -H "Content-Type: application/json" \
  -d '{"theme": "", "difficulty": 9}'
```

`422 Unprocessable Entity`:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Theme cannot be empty. Choose one of: forest, haunted, desert, coastal, frozen. Difficulty 9 is out of range. Use a whole number between 1 and 5.",
    "fields": {
      "theme": "Theme cannot be empty. Choose one of: forest, haunted, desert, coastal, frozen.",
      "difficulty": "Difficulty 9 is out of range. Use a whole number between 1 and 5."
    }
  }
}
```

| Input | Result |
|---|---|
| missing / `null` / `""` / whitespace theme | `422`: "Theme is required" / "Theme cannot be empty" |
| unknown theme (`"space"`) | `422`: "Unknown theme 'space'. Choose one of: ..." (long input is truncated in the message) |
| non-string theme (`7`, `[...]`) | `422`: "Theme must be text" |
| missing / `null` / `""` difficulty | `422`: "Difficulty is required" |
| `0`, `6`, `-1` | `422`: "Difficulty N is out of range" |
| `2.5`, `3.0`, `"hard"`, `true` | `422`: "Difficulty must be a whole number" (`true` is never treated as `1`) |
| both fields invalid | `422` with **both** fields reported at once |
| no body, malformed JSON, or a JSON array/string body | `422` with `fields.body` and an example of a valid body |
| `limit` outside 1-5 on `/recent` | `422` |
| unknown route / wrong method | `404` / `405` in the same shape |
| unexpected server error | `500` with a generic message; details are logged and never returned |

---

## Configuration

All settings come from environment variables and are optional. See `.env.example`.

| Variable | Default | Meaning |
|---|---|---|
| `RUNEROUTE_GENERATOR` | `template` | `template` or `llm` |
| `RUNEROUTE_LLM_MODEL` | `claude-opus-5-5` | Claude model used in `llm` mode |
| `RUNEROUTE_HISTORY_CAPACITY` | `100` | Quests kept in memory (min 5) |
| `ANTHROPIC_API_KEY` | none | Needed only for `llm` mode. The Anthropic SDK reads it directly |

Invalid values (for example `RUNEROUTE_GENERATOR=gpt`) log a warning and fall back to the default instead of crashing at startup.

### LLM mode (Claude)

```bash
export ANTHROPIC_API_KEY=sk-ant-...       # PowerShell: $env:ANTHROPIC_API_KEY="sk-ant-..."
export RUNEROUTE_GENERATOR=llm            # PowerShell: $env:RUNEROUTE_GENERATOR="llm"
uvicorn runeroute.main:app
```

`GET /api/health` reports `"generator": "llm"`, and each quest's `source` field shows whether Claude (`llm`) or the fallback (`template`) wrote it.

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
                 │        │      └── LLMQuestGenerator ──► Claude API               │
                 │        │              └─ on any failure ─► TemplateQuestGenerator│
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
| `generators/llm.py` | Claude generation through structured outputs, with fallback |
| `store.py` | In-memory history; `recent(limit)` returns newest first |
| `schemas.py` / `errors.py` | HTTP shapes and error translation |
| `api.py` | `create_app(generator, store)`: an app factory with injected dependencies |
| `main.py` | Production wiring (`uvicorn runeroute.main:app`) |

### How a template quest is built

1. Validate and normalise the input (`"  Forest "` becomes `Theme.FOREST`).
2. Look up the tier. Difficulty sets the antagonist's threat adjective, the stakes sentence, the **number of complications (0-4)**, the reward, the party level and the duration.
3. Randomly pick one giver, objective, location, antagonist and title adjective/noun from the theme's pools, plus *k* complications.
4. Treat that tuple of indices as a **fingerprint**. If it was already issued, pick again (bounded retries).
5. Render the fragments into fixed sentence shapes: description, ordered objectives, reward.

Each theme has 6 options per pool and 7 complications. That gives 6⁴ × 36 titles × C(7, k) combinations, which is tens of thousands to over a million per theme and tier, so retries are rare.

---

## Design decisions & trade-offs

- **Procedural default, LLM optional.** The brief asks for unique quests, quickly. Templates are instant, free, deterministic in tests and can't fail. An LLM writes richer prose but adds cost, latency and new ways to fail. Both are available behind the same `QuestGenerator` protocol, chosen by configuration, and the LLM generator wraps the template one as a fallback. That way the endpoint stays up even if the AI provider is down or the key is missing.
- **Uniqueness is guaranteed, not just likely.** The template generator remembers the fingerprints it has issued and re-rolls on collision. The LLM generator feeds recent titles back into the prompt. Every quest also gets a UUID.
- **Validation in one place.** The rules live in plain functions used by both the API and the generators. A direct library call is protected the same way as an HTTP call.
- **Request fields typed `Any` on purpose.** If Pydantic type-checked them first, users would see generic messages such as "Input should be a valid integer". Letting every value reach our validators gives one friendly, consistent message per field and reports all field errors at once.
- **`bool` is rejected as a difficulty.** In Python `True == 1`, so a naive `int` check would accept `{"difficulty": true}`.
- **Bounded history.** The brief asks for a simple list. A `deque(maxlen=N)` behaves like one but can't grow without limit on a long-running server. It's guarded by a lock because FastAPI runs sync endpoints in a thread pool. The trade-off is that history is lost on restart, which is acceptable for this scope. A database store only has to implement `add` and `recent`.
- **Sync endpoints.** The LLM call is blocking I/O. A sync `def` handler runs in FastAPI's worker threads, so it doesn't block the event loop, and the code stays simpler than full async.
- **Structured outputs for the LLM.** `messages.parse` with a Pydantic schema means no regex parsing of free text. Refusals, truncation and blank fields are still checked and lead to the fallback. Effort is set to `low` because this is a short creative task, which keeps latency and cost down.
- **Secrets.** The API key is read by the Anthropic SDK from the environment. It never passes through app code, logs or responses. `.env` is git-ignored and only `.env.example` is committed.
- **No leaked internals.** A catch-all handler turns unexpected exceptions into a generic `500` and logs the stack trace on the server. Unknown theme values are truncated before they're echoed back.
- **UI safety.** The page renders server data only through `textContent`, never `innerHTML`. The UI also doesn't duplicate validation: it sends what the user picked and shows the API's messages, so there's a single source of truth.

### Out of scope / future work

- Persistent storage (SQLite or Postgres) and per-user history
- Authentication and rate limiting, which matter most before exposing `llm` mode publicly because it costs money per request
- Async Anthropic client and streaming quest text into the UI
- Seeding a quest by ID so the exact same quest can be regenerated

---

## Testing

| File | Covers |
|---|---|
| `tests/test_validation.py` | Every accepted and rejected theme and difficulty, message wording, truncation |
| `tests/test_template_generator.py` | All 25 theme × tier combinations, difficulty scaling, 300-quest uniqueness, determinism, exhausted-retry safety |
| `tests/test_store.py` | Last-5 ordering, limits, eviction, concurrent writes |
| `tests/test_api.py` | Endpoints and status codes, every edge case in the error table, the 500 handler not leaking internals |
| `tests/test_llm_generator.py` | Prompt contents, fallback on connection/429/5xx/credential errors, refusal, truncation, empty output (uses a fake client, so no network or key) |
| `tests/test_main.py` | Settings parsing and generator wiring |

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
  generators/  base.py  content.py  template.py  llm.py
  static/index.html
tests/
requirements.txt  requirements-llm.txt  requirements-dev.txt  .env.example
```
