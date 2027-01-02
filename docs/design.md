# Study Buddy: design

Status: build steps 1 to 6 are built. Editing in the app is next.

## Goals

- Learn anything that can be written as short facts. German vocabulary is the first use, not a special case.
- Work well on phone and desktop, with progress synced between them.
- Be easy for other people to deploy and configure without editing the source.

### Not in the first version

- Sharing between users, or sign-up without a code
- Scored tests
- Offline study
- Image and audio uploads

## Core idea

**What you know is stored separately from how you are tested on it.**

- An **item** is one thing to learn, such as "Hund / dog / der".
- An **item type** says what an item looks like (its fields) and what can be asked about it (its templates). People define their own; the code has no idea what a "noun" is.
- A **section** says where an item lives, like a folder.

Each template turns an item into one question. "Hund" is entered once and gives a flip card, a "der, die or das?" question and a typed answer. Each question has its own schedule, because recognising a word is easier than recalling it.

```
Collection ──< Section ──< Section ...      where items live
     │            └──< Item
     │
     └──< Item type ──< Template            what items look like, what is asked
              └──< Item

Question = Item + Template
     ├── Progress    one per user and question
     └── Attempt     one per answer given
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
│   │   └── services/  # sessions, scheduling, import
│   ├── examples/      # sample collections
│   ├── migrations/
│   ├── tests/
│   ├── study.toml     # site settings
│   └── pyproject.toml
├── docs/
└── vercel.json        # sends /api/* to the backend, the rest to the frontend
```

- **The backend owns all the rules:** login, validation, choosing questions, and scheduling. The frontend displays, collects and checks answers.
- **The frontend is a static single-page app** (`ssr: false`). Everything is behind a login, so rendering pages on a server adds little and would mean a second server passing cookies along.
- **One domain.** The browser calls `/api` on the same address, so there is no cross-origin setup. In development, Nuxt passes `/api` to the local backend.
- **One set of types.** TypeScript types are generated from FastAPI's OpenAPI description. CI fails if they are out of date.
- **Locked by default.** A route is only reachable without a login if it is on a short list in `main.py`.
- **The backend keeps nothing in memory between requests**, because it runs as Vercel Functions.

### Hosting

Both parts deploy together using [Vercel Services](https://vercel.com/docs/services), which is in beta as of December 2026. If it proves unreliable, the same two folders can become two Vercel projects, with the frontend forwarding `/api`.

A Docker Compose file will run the frontend, backend and Postgres together, for people hosting elsewhere.

## Data model

Every table also has `id` (UUID), `created_at` and `updated_at`, except `attempts`, which are never edited and have no `updated_at`. The browser chooses the `id` of an attempt, so sending one twice saves it once. Tables are added by the build step that first needs them. Item types, templates and items also have a `position`, to keep the order of the file.

### users

| Column | Type | Notes |
|---|---|---|
| `username` | text | Unique. 3 to 30 lowercase letters, numbers, `-` and `_`. Null until the owner has set up their account |
| `password_hash` | text | `scrypt`, with its settings and salt |
| `is_owner` | boolean | True for one row, which is created by the first migration |
| `session_version` | integer | Goes up to log out every device |
| `reset_hash`, `reset_expires` | text, timestamp | For a one-time link to choose a new password. Only a hash of the link's token is kept |

Everything else belongs to a user, directly or through a collection, and is deleted with them. There are no email addresses, so nothing has to be sent and no contact details are held.

### login_attempts

Wrong passwords, sign-up codes and site passwords, by network address. Has no `updated_at`.

### collections

| Column | Type | Notes |
|---|---|---|
| `user_id` | FK | Owner |
| `key` | text | Stable name used by import, unique per user, e.g. `german-a1` |
| `name`, `description` | text | |
| `lang` | text | Language of the prompts, labels and any field without its own `lang`. Defaults to `en` |

The collection is the unit that is imported, exported and shared.

### sections

| Column | Type | Notes |
|---|---|---|
| `collection_id` | FK | |
| `parent_id` | FK | Another section in the same collection. Null at the top level |
| `key`, `name` | text | `key` is unique among its siblings |
| `position` | integer | Display order |

Sections nest to any depth, e.g. `verbs/sports`. Studying a section includes everything below it. They are optional.

### item_types

| Column | Type | Notes |
|---|---|---|
| `collection_id` | FK | |
| `key`, `name` | text | `key` is unique per collection, e.g. `verb` |
| `fields` | jsonb | Ordered field definitions, see below |

A field definition has:

| Property | Notes |
|---|---|
| `key`, `label` | |
| `type` | `text`, `choice` or `list` |
| `required` | Defaults to false |
| `choices` | For `choice` only, e.g. `["der", "die", "das"]` |
| `lang` | Optional language code, e.g. `de`, used for reading aloud and spellcheck |

**Basic type:** a collection that defines no item types gets one called `basic`, with required `front` and `back` text fields, optional `hint` and `explanation` fields, and one flip template that uses them. It is copied in as an ordinary item type, so it can be edited like any other.

Fields and templates can be added later without affecting progress. An item's type cannot be changed once it is created.

### items

| Column | Type | Notes |
|---|---|---|
| `collection_id` | FK | |
| `item_type_id` | FK | Must belong to the same collection |
| `section_id` | FK | Null when not in a section |
| `key` | text | Stable name used by import, unique per collection |
| `values` | jsonb | Checked against the item type's `fields` on every write |
| `tags` | text[] | For anything that cuts across sections, e.g. `irregular`, `chapter-3` |
| `suspended` | boolean | Hidden from review without losing progress. Added with editing |

An item lives in one section. Moving it keeps its progress.

### templates

| Column | Type | Notes |
|---|---|---|
| `item_type_id` | FK | |
| `key`, `name` | text | `key` is unique per item type. `name` is optional, and is shown as the question type |
| `type` | text | `flip`, `choice` or `typed` |
| `prompt` | text | Text with placeholders, e.g. `{{word}}` |
| `answer` | text[] | Keys of the fields holding the answer. Files may give one key or a list of up to 6. Only `flip` allows several |
| `hint` | text | Optional. Help to show before answering. Text with placeholders, like `prompt` |
| `explanation` | text | Optional. Shown with the answer. Text with placeholders, like `prompt` |
| `options` | jsonb | Settings for the type, see below |
| `enabled` | boolean | |

A template skips any item that has no value for a field its `prompt` or `answer` uses. A noun with no plural never gets the plural question. A missing value in the `hint` or `explanation` only leaves out that hint or explanation, and the question is still asked.

### progress

Unique on `user_id` + `item_id` + `template_id`. No row means the question is new.

Holds what the scheduler needs: `stability`, `difficulty`, `due` and `last_review`. `due` is the start of a day in the site's time zone. Times are stored in UTC. The `state` and `step` of an `fsrs` card are not stored, because scheduling in whole days leaves them always the same.

Review and lapse counts come from `attempts`.

Progress belongs to the item and template, so editing or re-importing them keeps it. Deleting an item, template or collection deletes its progress and attempts, and the app says so first.

### attempts

| Column | Type | Notes |
|---|---|---|
| `user_id`, `item_id`, `template_id` | FK | |
| `answered_at` | timestamp | When the answer was given, which can be before it was saved |
| `result` | text | `wrong`, `partial` or `right`, for every exercise type |
| `parts` | jsonb | For multi-part questions, the result of each part by field key |
| `hint_used` | boolean | Whether the hint was shown before answering |
| `rating` | text | What the scheduler was given: `again`, `hard` or `good`. Null when the answer was practice and changed nothing |
| `previous` | jsonb | The progress before this answer, for undo. Null if the question was new |
| `response` | text | What was typed or chosen |
| `duration_ms` | integer | |

Attempts are never edited, and only undo removes one. They supply the stats, and allow progress to be rebuilt if the scheduler changes.

## Exercise types

| Type | How it works | Who decides the result |
|---|---|---|
| `flip` | Show the prompt, reveal the answer | You do |
| `choice` | Pick from several options | The app. You can say that you guessed |
| `typed` | Type the answer | The app, which suggests `partial` for a near miss. You can change it |

### Results

| Button | Key | Result | Rating | Meaning |
|---|---|---|---|---|
| Didn't know it | 1 | `wrong` | `again` | Wrong, or no idea |
| Partially knew it | 2 | `partial` | `hard` | Had the idea but not all of it, such as the spelling |
| Nailed it | 3 | `right` | `good` | Completely right |

The scheduler treats `hard` as a success and would make the gap longer, which is too generous for a partial answer. So **a partial answer never makes the gap longer**: the next review is the scheduler's date or the previous gap repeated, whichever is sooner. A new question has no previous gap to repeat, so it uses the scheduler's date.

The scheduler's `easy` rating is not used.

### Hints and explanations

What helps depends on what is being asked: "related to the English word hound" helps with Hund → dog, but gives away dog → Hund. So the template chooses them, and the words themselves are ordinary fields on the item:

```json
"fields": [
  { "key": "word", "label": "German", "required": true, "lang": "de" },
  { "key": "meaning", "label": "English", "required": true },
  { "key": "hint-english", "label": "Hint for the English" },
  { "key": "hint-german", "label": "Hint for the German" },
  { "key": "note", "label": "Explanation" }
],
"templates": [
  { "key": "recognise", "type": "flip", "prompt": "{{word}}", "answer": "meaning", "hint": "{{hint-english}}", "explanation": "{{note}}" },
  { "key": "recall", "type": "flip", "prompt": "{{meaning}}", "answer": "word", "hint": "{{hint-german}}", "explanation": "{{note}}" }
]
```

- Templates can share a field, have one each, use fixed text, or reuse a fact, such as `"hint": "It's a {{gender}} word"`.
- A hint cannot use a field from the template's own `answer`, as it would give the answer away. Import reports this as a mistake.
- **Show hint** is a button, with `H` as its key, and only appears when there is a hint. It goes once the answer is shown.
- The explanation appears below the answer, for every exercise type.
- Both keep their line breaks and have a speaker button. With automatic reading on, a hint is read when it is shown. Explanations are only read when asked for, as they can be long.

**Using the hint limits the result to `partial`**, so the gap does not grow until the question is answered without help. "Nailed it" is not offered. In a multi-part question each part can still be marked `right`, but the whole is at most `partial`. A `wrong` answer is still `wrong`. The backend applies this limit, for every exercise type.

The limit lasts for one showing of the question. If it returns later in the session, the hint is hidden again.

### Scheduling

Questions are scheduled in whole days, with three changes to how `fsrs` works by default:

- **No learning steps.** By default a new question returns 10 minutes after being answered correctly, so finished questions would keep showing as due. The session handles repeats within a day instead.
- **`wrong` always means tomorrow**, however long the gap was.
- **The longest gap is 60 days**, set by `max_gap_days`. For every 1,000 questions known well, that is about 17 reviews a day.

| Answers | Days until it returns, after each answer |
|---|---|
| Always `right` | 2, 11, 46, 60, 60 |
| `wrong`, then `right` | 1, 2, 6, 17, 44, 60 |
| `partial`, then `right` | 1, 5, 17, 50, 60 |
| `right` three times, `partial`, `right` | 2, 11, 46, 46, 60 |
| `right` three times, `wrong`, then `right` | 2, 11, 46, 1, 5, 12, 28, 60 |

Real gaps vary slightly, so that questions learned together do not all return together. They never go over the longest gap.

**An answer sets the schedule if the question is new or due.** Any other answer is practice: it is saved, but only `wrong` changes the schedule, bringing the question back tomorrow. Further `wrong` answers on the same day change nothing more. This covers repeats within a session and practising ahead.

A question is due from the start of its due day, in the site's time zone, so one answered in the evening can be reviewed the next morning.

### Multi-part questions

A `flip` template can list several answer fields, such as the present, past and future of a verb. Each part is marked on its own:

- all `right` is `right` (or `partial` if the hint was used), all `wrong` is `wrong`, and anything else is `partial`
- the question has one schedule and always comes back whole
- each part's mark is saved, to show which one is holding a question back

This suits small sets that belong together, ideally about three parts. Use separate templates when parts are unrelated or one is much harder, because the weakest part sets the pace for all of them.

### Reading aloud

The browser's built-in speech reads the question type, prompt and answer. Nothing is sent to our backend.

- The backend sends prompts in pieces, each with its language, so "Plural of Hund" uses an English voice and then a German one.
- Text is never read by a voice for another language. Without a matching voice, the speaker button is hidden.
- Reading automatically is a per-device setting, kept in the browser. The answer is only read after the card is flipped.

### Multiple choice

Tapping an option, or pressing its number, answers the question. The right option is then highlighted, with the explanation. The answer is saved on continuing, so Undo can take back a mistaken tap.

**"I guessed"** is offered after a right answer, and makes it `partial`. Otherwise a pure guess at der/die/das would count as known a third of the time.

**Wrong options** come from the first of these that applies:

1. A field on the item, named in `options.from`, for hand-written questions. Up to 5
2. The answer field's `choices`, such as der/die/das. They stay in the order of the file. Up to 6 options in all
3. Answers from 3 other items of the same type, preferring those in the same section, then those sharing a tag

Options are shuffled, except for `choices`. Other items are left out if their answer would also be right: if it shares a value with the real answer, or if their prompt asks the same thing. With fewer than two options, the question falls back to `flip`.

### Typed answers

After checking, the app shows what was typed, the right answer and the result buttons, with its suggestion highlighted. Any result can be picked, as the answer may be a valid synonym.

| Suggestion | When |
|---|---|
| `right` | The same, ignoring spaces at the ends, closing punctuation and letter case |
| `partial` | The same apart from accents or case, or a near miss: one letter wrong, missing, extra or swapped with its neighbour. Two in answers of 8 letters or more, none in answers of up to 3 |
| `wrong` | Anything else, including nothing at all. Different numbers are never a near miss, as 1945 is not nearly 1946 |

- `options.caseSensitive` makes a wrong capital `partial`, which suits German nouns.
- An answer field of type `list` accepts any of its values.
- The letters outside A to Z that appear in this field's answers, such as ä and ß, are offered as buttons. None are offered if there are more than 12, as the language then needs its own keyboard.
- Autocorrect, capitalising and spellcheck are switched off.

### Adding more types

New types are added as a frontend component, plus anything it needs from the backend in `exercises.py`. The data model does not change.

## Review session

1. Gather one batch of questions from the chosen collection or section, including everything below it: due ones first, most overdue first, then new ones in file order.
2. Keep questions about the same item apart, so one does not give away another.
3. After each answer, save the attempt and the new progress together.
4. Bring questions back in the same session, depending on the result:
   - `wrong`: after about 5 more questions, or at the end if fewer remain
   - `partial`: once more at the end
   - `right`: finished
5. At the end, show what is left, and offer another batch. When nothing is due or new, offer to practise anyway.

**There is no daily limit.** Batches can be studied one after another until nothing is due or new, and practice after that is unlimited.

**The batch size is chosen on the home screen:** 10, 20, 50, 100, or any number up to 500. It counts questions, not items, so an item with three templates uses three. Repeats within the session are extra. Each device remembers its own choice, and starts from `batch_size`.

The home screen shows how many are due and new for each collection and section, or when the next one is due.

**Undo** takes back the last answer in the session. It removes the attempt and restores the progress saved with it. If another device has rescheduled the question since, undo is refused.

**Saving happens in the background**, so cards move on at once. Answers that could not be sent stay in the browser and are retried in order, with a "not saved yet" note. Each is sent with how long ago it was given, which decides the day it counts for without relying on the device's clock. The backend ignores repeats. An answer for a card that has since been deleted or given different parts is dropped, with a message.

**Answers are checked in the browser**, so cards respond at once and work without a connection. The right answer is therefore sent with the question. Someone could look it up in the developer tools, but would only be fooling themselves. Scheduling happens in the backend. Another device carries on with whatever is still due, but not with repeats waiting in an unfinished session.

"Today" follows the time zone in the site config.

## Content format

A collection is one JSON file:

```json
{
  "version": 1,
  "key": "german-a1",
  "name": "German A1",
  "itemTypes": [
    {
      "key": "noun",
      "name": "Noun",
      "fields": [
        { "key": "word", "label": "German", "type": "text", "required": true, "lang": "de" },
        { "key": "meaning", "label": "English", "type": "list", "required": true },
        { "key": "gender", "label": "Gender", "type": "choice", "choices": ["der", "die", "das"], "required": true }
      ],
      "templates": [
        { "key": "recognise", "name": "German to English", "type": "flip", "prompt": "{{word}}", "answer": "meaning" },
        { "key": "recall", "name": "English to German", "type": "typed", "prompt": "{{meaning}}", "answer": "word", "options": { "caseSensitive": true } },
        { "key": "gender", "name": "Gender", "type": "choice", "prompt": "___ {{word}}", "answer": "gender" }
      ]
    },
    {
      "key": "rule",
      "name": "Grammar rule",
      "fields": [
        { "key": "question", "label": "Question", "type": "text", "required": true },
        { "key": "explanation", "label": "Explanation", "type": "text", "required": true }
      ],
      "templates": [
        { "key": "explain", "name": "Explain the rule", "type": "flip", "prompt": "{{question}}", "answer": "explanation" }
      ]
    }
  ],
  "sections": [
    { "path": "nouns", "name": "Nouns" },
    { "path": "nouns/animals", "name": "Animals" },
    { "path": "grammar", "name": "Grammar" },
    { "path": "grammar/rules", "name": "Rules" }
  ],
  "items": [
    { "key": "hund", "type": "noun", "section": "nouns/animals", "values": { "word": "Hund", "meaning": ["dog"], "gender": "der" } },
    { "key": "verb-second", "type": "rule", "section": "grammar/rules", "values": { "question": "Where does the verb go in a main clause?", "explanation": "In second position" }, "tags": ["word-order"] }
  ]
}
```

- `sections` is optional and sets names and order. A path used by an item but not listed is created, named after its key.
- `type` can be left out when the collection has only one item type.

The smallest useful collection has no item types or sections, so it uses the basic type:

```json
{
  "version": 1,
  "key": "chemistry",
  "name": "Chemistry",
  "items": [
    { "key": "gold", "values": { "front": "Symbol for gold", "back": "Au" } }
  ]
}
```

One-off quiz questions are another item type:

```json
{
  "version": 1,
  "key": "capitals-quiz",
  "name": "Capitals quiz",
  "itemTypes": [
    {
      "key": "question",
      "name": "Question",
      "fields": [
        { "key": "question", "label": "Question", "type": "text", "required": true },
        { "key": "answer", "label": "Answer", "type": "text", "required": true },
        { "key": "wrong", "label": "Wrong options", "type": "list" }
      ],
      "templates": [
        { "key": "quiz", "name": "Quiz", "type": "choice", "prompt": "{{question}}", "answer": "answer", "options": { "from": "wrong" } }
      ]
    }
  ],
  "items": [
    { "key": "australia", "values": { "question": "What is the capital of Australia?", "answer": "Canberra", "wrong": ["Sydney", "Melbourne", "Perth"] } }
  ]
}
```

CSV import adds items of one type to an existing collection: one column per field, plus `key`, `section` and `tags`. Lists are separated by `|`.

### Import rules

- Show a preview of what will be added and changed before saving anything.
- Match on `key`. Matching items are updated and keep their progress, even if their section changes. A changed item type is an error.
- The file wins over in-app edits for the items it contains.
- A file for an existing collection can leave out `itemTypes`, to add items without repeating how they work.
- Never delete unless asked. Items missing from the file are left alone and listed in the preview. A tick box, off by default, removes everything that is not in the file.
- The result must be valid as a whole, including what is already in the app. For example, a field cannot become required while an item has no value for it.
- If the collection changes between the preview and saving, the file has to be checked again.
- Save everything or nothing. Errors name the item and field, and all of them are listed.
- Files can be up to 3 MB and 10,000 items. JSON can also be pasted, including from an AI chat, where it is often wrapped in a code block.

Export produces the same JSON, so it also works as a content backup. It does not include progress. Exporting and importing again changes nothing.

The import page can copy instructions for an AI, which describe the format, explain how to write hints that do not give the answer away, and, for an existing collection, its item types and what it already has.

## Configuration

| What | Where |
|---|---|
| Time zone, starting batch size, longest gap, most users. Later: site name, theme colours, enabled exercise types | `backend/study.toml` |
| `DATABASE_URL`, `APP_PASSWORD`, `SESSION_SECRET`, `SIGNUP_CODE` | Environment variables |
| Sections, item types and templates | Database, through import or the app |

```toml
timezone = "Australia/Sydney"
batch_size = 20
max_gap_days = 60
max_users = 20
```

The frontend reads the settings it needs from `GET /api/config`, so there is only one file to edit.

No subject-specific content or logic belongs in the source. Sample collections live in `backend/examples/`, because Vercel packages the backend from its own folder.

## Technical choices

| Need | Choice |
|---|---|
| Frontend | Nuxt 4 |
| Backend | FastAPI on Python 3.14 |
| Database | Postgres; Neon suggested, any Postgres should work |
| Database access | SQLAlchemy, with Alembic for migrations |
| Validation | Pydantic, plus checks of each item against its type's `fields` |
| Scheduling | `fsrs` (Python) |
| Login | Usernames and passwords (`scrypt`, built into Python), and a signed session cookie |
| Tests | pytest for the backend, Vitest for the frontend |

### Accounts

- **The owner** is whoever deployed the site. The first time, it asks for `APP_PASSWORD` and then a username and password. The owner account exists from the start, so anything saved before there were several users stays with it. `APP_PASSWORD` can set a new username and password for the owner at any time, in case they are forgotten.
- **Everyone else signs up** with `SIGNUP_CODE`, which the owner passes on as a link. It must be at least 16 characters, so that bots cannot guess it. Without one, sign-ups are closed. `max_users` limits the damage if it leaks.
- **The owner's page** lists usernames, removes people, and makes a one-time link for someone to choose a new password. The link lasts 3 days. It does not show what anyone studies.
- **People see only their own data.** Every query is limited to the current user, and asking for anyone else's gives the same answer as asking for something that does not exist.

Passwords are at least 10 characters. Changing or resetting one logs out that person's other devices. People can delete their own account, except for the owner.

Codes and tokens in links come after a `#`, so they are never sent to the server as part of an address, where they could end up in logs.

Answers waiting in the browser are kept with the user who gave them, and the backend refuses any that arrive under another login. Otherwise, sharing a device could save them to the wrong person.

### Login

Every API route requires login, except `/api/health`, `/api/config` and those for logging in, signing up and choosing a new password. This includes the API docs. The frontend's files are public but contain no study data. The cookie is `HttpOnly`, `Secure` and `SameSite=Lax`, and lasts 90 days. It is checked against the user on every request, so removing someone takes effect at once. Changing `SESSION_SECRET` logs out everyone, and nobody can log in without it.

After 5 wrong tries in 15 minutes, an address has to wait. This counts passwords, codes and the site password together. A successful login does not clear the count, as someone with an account could then guess for ever. Wrong tries are kept in a small database table for a day, since nothing is kept in memory.

### Deploying

Migrations run during each deploy, against that deploy's own database. Each preview branch gets its own copy of the database, so it cannot change the live one. If a migration fails, the deploy stops. The old version keeps running while a migration is applied, so migrations must not break it.

The database and backend should be in the same region. Prompts and answers are shown as plain text, never as HTML, because collections may come from other people.

## Build order

1. **Split and prove hosting:** move Nuxt into `frontend/`, add a FastAPI `/api/health`, and confirm both work on the live domain and in the chosen region
2. **Study loop:** flip cards served by the backend from an example file, no database
3. **Persistence**, in three parts: database and login; JSON import; saved progress and scheduling
4. **Hints and explanations**
5. **More exercises:** multiple choice and typed answers
6. **Several users**
7. **Editing:** create and edit collections, sections, item types and items in the app, CSV import, export
8. **Sharing:** Deploy to Vercel button, Docker Compose, setup guide, licence
9. **Later:** stats, home screen install, pronunciation, scored tests, sharing between users, a time zone per user

## Questions to settle

1. **Licence:** MIT is suggested. It lets anyone use, change and host the project.
2. **Order of templates:** should harder ones, such as typed recall, wait until the easier one has been learned? The suggestion is no for now, as it can be added later as a template option.
