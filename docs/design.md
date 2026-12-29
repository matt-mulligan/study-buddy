# Study Buddy: design

Status: draft for review. Nothing described here is built yet.

## Goals

- Learn anything that can be written as short facts. German vocabulary is the first use, not a special case.
- Work well on phone and desktop, with progress synced between them.
- Be easy for other people to deploy and configure without editing the source.

### Not in the first version

- Several users per deployment, sharing, or public sign-up
- Scored tests
- Offline study
- Image and audio uploads

## Core idea

**What you know is stored separately from how you are tested on it.**

"Hund / dog / der" is entered once. Templates turn it into a flip card, a "der, die or das?" question and a typed answer. Each of those has its own schedule, because recognising a word is easier than recalling it.

```
Collection ──< Item ──────┐
     │                    ├──< Progress   (one per user + item + template)
     └─────< Template ────┘
                          └──< Attempt    (one per answer given)
```

## Architecture

```
Browser ── Nuxt frontend (static files)
   └────── /api/* ── FastAPI backend ── Postgres
```

```
study-buddy/
├── frontend/          # Nuxt: pages, components, exercise screens
├── backend/
│   ├── app/
│   │   ├── main.py    # app and routes
│   │   ├── models.py  # database tables
│   │   ├── schemas.py # request, response and import formats
│   │   ├── grading/   # one module per exercise type
│   │   └── services/  # sessions, scheduling, import
│   ├── migrations/
│   ├── tests/
│   ├── study.toml     # site settings
│   └── pyproject.toml
├── examples/          # sample collections
├── docs/
└── vercel.json        # sends /api/* to the backend, the rest to the frontend
```

- **The backend owns all the rules:** login, validation, choosing questions, grading and scheduling. The frontend only displays and collects.
- **The frontend is a static single-page app** (`ssr: false`). Everything is behind a login, so rendering pages on a server adds little and would mean a second server passing cookies along.
- **One domain.** The browser calls `/api` on the same address, so there is no cross-origin setup. In development, Nuxt passes `/api` to the local backend.
- **One set of types.** TypeScript types are generated from FastAPI's OpenAPI description. CI fails if they are out of date.
- **The backend keeps nothing in memory between requests**, because it runs as Vercel Functions.

### Hosting

Both parts deploy together using [Vercel Services](https://vercel.com/docs/services), which is in beta as of December 2026. If it proves unreliable, the same two folders can become two Vercel projects, with the frontend forwarding `/api`.

A Docker Compose file will run the frontend, backend and Postgres together, for people hosting elsewhere.

## Data model

Every table also has `id` (UUID), `created_at` and `updated_at`, except `attempts`, which are never edited and have no `updated_at`.

### users

One row, created at setup. Owned data points to it from the start, so more users can be added without restructuring.

### collections

| Column | Type | Notes |
|---|---|---|
| `user_id` | FK | Owner |
| `key` | text | Stable name used by import, unique per user, e.g. `german-a1` |
| `name`, `description` | text | |
| `fields` | jsonb | Ordered field definitions, see below |
| `settings` | jsonb | Overrides, e.g. new questions per day |

A field definition has:

| Property | Notes |
|---|---|
| `key`, `label` | |
| `type` | `text`, `choice` or `list` |
| `required` | Defaults to false |
| `choices` | For `choice` only, e.g. `["der", "die", "das"]` |
| `lang` | Optional language code, used for pronunciation and spellcheck |

### items

| Column | Type | Notes |
|---|---|---|
| `collection_id` | FK | |
| `key` | text | Stable name used by import, unique per collection |
| `values` | jsonb | Checked against the collection's `fields` on every write |
| `tags` | text[] | e.g. `noun`, `chapter-3` |
| `suspended` | boolean | Hidden from review without losing progress |

### templates

| Column | Type | Notes |
|---|---|---|
| `collection_id` | FK | |
| `key`, `name` | text | `key` is unique per collection |
| `type` | text | `flip`, `choice` or `typed` |
| `prompt` | text | Text with placeholders, e.g. `{{word}}` |
| `answer` | text | Key of the field holding the answer |
| `options` | jsonb | Settings for the type, see below |
| `tags` | text[] | Optional: only use items with one of these tags |
| `enabled` | boolean | |

A template skips any item that has no value for a field it uses. Verbs have no gender, so they never get the gender question.

### progress

Unique on `user_id` + `item_id` + `template_id`. No row means the question is new.

Holds the state of an `fsrs` card: `state`, `step`, `stability`, `difficulty`, `due` and `last_review`. Indexed on `user_id` + `due`. Times are stored in UTC.

Review and lapse counts are not part of that state. They come from `attempts`.

### attempts

| Column | Type | Notes |
|---|---|---|
| `user_id`, `item_id`, `template_id` | FK | |
| `rating` | text | `again`, `hard`, `good` or `easy` |
| `correct` | boolean | Null for flip cards, which are self-rated |
| `response` | text | What was typed or chosen |
| `duration_ms` | integer | |

Attempts are append-only. They supply the stats, and allow progress to be rebuilt if the scheduler changes.

## Exercise types

| Type | How it works | Rating |
|---|---|---|
| `flip` | Show the prompt, reveal the answer | You choose again, hard, good or easy |
| `choice` | Pick from several options | Right is `good`, wrong is `again` |
| `typed` | Type the answer | Right is `good`, wrong is `again`, with an "I was right" override |

**Wrong options for `choice`** come from the first of these that applies:

1. A field on the item, named in `options.from`, for hand-written questions
2. The answer field's `choices`, such as der/die/das
3. Answers from other items in the collection, preferring items that share a tag

With fewer than two distinct options, the question falls back to `flip`.

**Typed answers** ignore surrounding spaces and, by default, letter case. Case can be made to matter per template, which suits German nouns. An answer field of type `list` accepts any of its values.

New types are added as a frontend component plus a backend grading module. The data model does not change.

## Review session

1. Gather due questions, then new ones up to the daily limit.
2. Keep questions about the same item apart, so one does not give away another.
3. After each answer, save the attempt and the new progress together.
4. Bring `again` questions back later in the same session.

Grading and scheduling happen in the backend. For `choice` and `typed`, the correct answer is only sent to the browser after a response. Every answer is saved immediately, so a session can start on a phone and finish on a desktop.

"Today" follows the time zone in the site config.

## Content format

A collection is one JSON file:

```json
{
  "version": 1,
  "key": "german-a1",
  "name": "German A1",
  "fields": [
    { "key": "word", "label": "German", "type": "text", "required": true, "lang": "de" },
    { "key": "meaning", "label": "English", "type": "list", "required": true },
    { "key": "gender", "label": "Gender", "type": "choice", "choices": ["der", "die", "das"] }
  ],
  "templates": [
    { "key": "recognise", "name": "German to English", "type": "flip", "prompt": "{{word}}", "answer": "meaning" },
    { "key": "recall", "name": "English to German", "type": "typed", "prompt": "{{meaning}}", "answer": "word", "options": { "caseSensitive": true } },
    { "key": "gender", "name": "Gender", "type": "choice", "prompt": "___ {{word}}", "answer": "gender" }
  ],
  "items": [
    { "key": "hund", "values": { "word": "Hund", "meaning": ["dog"], "gender": "der" }, "tags": ["noun", "animals"] },
    { "key": "laufen", "values": { "word": "laufen", "meaning": ["to run", "to walk"] }, "tags": ["verb"] }
  ]
}
```

One-off quiz questions use the same format:

```json
{
  "version": 1,
  "key": "capitals-quiz",
  "name": "Capitals quiz",
  "fields": [
    { "key": "question", "label": "Question", "type": "text", "required": true },
    { "key": "answer", "label": "Answer", "type": "text", "required": true },
    { "key": "wrong", "label": "Wrong options", "type": "list" }
  ],
  "templates": [
    { "key": "quiz", "name": "Quiz", "type": "choice", "prompt": "{{question}}", "answer": "answer", "options": { "from": "wrong" } }
  ],
  "items": [
    { "key": "australia", "values": { "question": "What is the capital of Australia?", "answer": "Canberra", "wrong": ["Sydney", "Melbourne", "Perth"] } }
  ]
}
```

CSV import adds items to an existing collection: one column per field, plus `key` and `tags`. Lists are separated by `|`.

### Import rules

- Show a preview of what will be added and changed before saving anything.
- Match on `key`. Matching items are updated and keep their progress.
- The file wins over in-app edits for the items it contains.
- Never delete. Items missing from the file are left alone and listed in the preview.
- Save everything or nothing. Errors name the item and field.

Export produces the same JSON, so it also works as a content backup. It does not include progress.

## Configuration

| What | Where |
|---|---|
| Site name, theme colours, time zone, default daily limit, enabled exercise types | `backend/study.toml` |
| `DATABASE_URL`, `APP_PASSWORD`, `SESSION_SECRET` | Environment variables |
| Fields, templates and collection settings | Database, through import or the app |

The frontend reads the settings it needs from `GET /api/config`, so there is only one file to edit.

No subject-specific content or logic belongs in the source. Sample collections live in `examples/`.

## Technical choices

| Need | Choice |
|---|---|
| Frontend | Nuxt 4 |
| Backend | FastAPI on Python 3.14 |
| Database | Postgres; Neon suggested, any Postgres should work |
| Database access | SQLAlchemy, with Alembic for migrations |
| Validation | Pydantic, including models built from each collection's `fields` |
| Scheduling | `fsrs` (Python) |
| Login | One password and a signed session cookie |
| Tests | pytest for the backend, Vitest for the frontend |

Every API route requires login, except login, `/api/config` and `/api/health`. The frontend's files are public but contain no study data. The cookie is `HttpOnly`, `Secure` and `SameSite=Lax`. Login attempts are rate limited using a small database table, since nothing is kept in memory.

Migrations are run as a deliberate step, not on every deploy, so a preview deployment cannot change the live database.

The database and backend should be in the same region. Prompts and answers are shown as plain text, never as HTML, because collections may come from other people.

## Build order

1. **Split and prove hosting:** move Nuxt into `frontend/`, add a FastAPI `/api/health`, and confirm both work on the live domain and in the chosen region
2. **Study loop:** flip cards served by the backend from an example file, no database
3. **Persistence:** database, login, JSON import, scheduling
4. **More exercises:** multiple choice and typed answers
5. **Editing:** create and edit collections and items in the app, CSV import, export
6. **Sharing:** Deploy to Vercel button, Docker Compose, setup guide, licence
7. **Later:** stats, home screen install, pronunciation, scored tests, several users

## Questions to settle

1. **Licence:** MIT is suggested. It lets anyone use, change and host the project.
2. **New questions per day:** 20 per collection is suggested. This counts questions, not items, so an item with three templates uses three.
3. **Order of templates:** should harder ones, such as typed recall, wait until the easier one has been learned? The suggestion is no for now, as it can be added later as a template option.
