"""Instructions for asking an AI to write a collection file."""

from app.schemas import Collection
from app.services import files

RULES = """\
Rules:
- Reply with one JSON code block and nothing else.
- "version" is always 1.
- Every "key" uses only lowercase letters, numbers and hyphens, such as "c-major". Item keys must all be different.
- "values" holds one entry per field, by the field's key. Leave out optional fields that do not apply. Never use null or empty text.
- A "list" field takes a list of text, such as ["to run", "to walk"]. A "choice" field takes one of its "choices". All other values are text.
- "section" is optional. It is a path of keys such as "verbs/sports".
- Hints are shown before answering, and explanations afterwards. Both are optional, so leave them out where they would not help.
- A hint must never contain the answer, or a translation of it. What helps in one direction can give away the other, so questions asked in opposite directions need their own hints.
- Check that every fact, spelling and translation is right. Leave an item out if you are not sure.
"""

NEW = """\
Write a collection for a flashcard app, as JSON.

For simple cards with a front and a back, use this format:

```json
{
  "version": 1,
  "key": "chemistry",
  "name": "Chemistry",
  "description": "Symbols for common elements",
  "items": [
    { "key": "gold", "section": "metals", "values": { "front": "Symbol for gold", "back": "Au", "hint": "Two letters, not starting with G", "explanation": "From aurum, the Latin word for gold" } },
    { "key": "oxygen", "section": "gases", "values": { "front": "Symbol for oxygen", "back": "O" } }
  ]
}
```

If each item has more than two facts, define your own item types instead. Each has fields, and templates that turn an item into questions:

```json
{
  "version": 1,
  "key": "french-basics",
  "name": "French basics",
  "itemTypes": [
    {
      "key": "verb",
      "name": "Verb",
      "fields": [
        { "key": "word", "label": "French", "type": "text", "required": true, "lang": "fr" },
        { "key": "meaning", "label": "English", "type": "list", "required": true },
        { "key": "present", "label": "Present", "type": "text", "lang": "fr" },
        { "key": "future", "label": "Future", "type": "text", "lang": "fr" },
        { "key": "hint-english", "label": "Hint for the English", "type": "text" },
        { "key": "hint-french", "label": "Hint for the French", "type": "text" },
        { "key": "note", "label": "Explanation", "type": "text" }
      ],
      "templates": [
        { "key": "recognise", "name": "French to English", "type": "flip", "prompt": "{{word}}", "answer": "meaning", "hint": "{{hint-english}}", "explanation": "{{note}}" },
        { "key": "recall", "name": "English to French", "type": "flip", "prompt": "{{meaning}}", "answer": "word", "hint": "{{hint-french}}", "explanation": "{{note}}" },
        { "key": "tenses", "name": "Tenses", "type": "flip", "prompt": "Conjugate {{word}}", "answer": ["present", "future"] }
      ]
    }
  ],
  "sections": [{ "path": "verbs", "name": "Verbs" }],
  "items": [
    { "key": "parler", "type": "verb", "section": "verbs", "values": { "word": "parler", "meaning": ["to speak"], "present": "il parle", "future": "il parlera", "hint-english": "Think of a parlour, a room for conversation", "hint-french": "Starts with P", "note": "A regular -er verb, so many others follow its pattern" } }
  ]
}
```

"lang" is the language of a field, so that it is read aloud by the right voice. "answer" is one field, or a list of up to 6. "hint" and "explanation" are optional, and can use fields and fixed text just like "prompt".

"""

EXISTING = """\
Write more items for a collection in a flashcard app, as JSON.

This is the collection, with a few of its items as examples:

```json
{sample}```

Reply with a file that has only "version", "key", "name" and "items". Keep the same "key" and "name", and use the item types above. Include only new items, not these:

{keys}

"""

MAX_KEYS = 1000


def instructions(collection: Collection | None) -> str:
    if collection is None:
        intro = NEW
    else:
        examples = {i.type: i for i in reversed(collection.items)}
        sample = collection.model_copy(update={"items": list(examples.values())})
        keys = ", ".join(i.key for i in collection.items[:MAX_KEYS]) or "(there are none yet)"
        intro = EXISTING.replace("{sample}", files.write(sample)).replace("{keys}", keys)
    return f"{intro}{RULES}\nWhat I would like to learn:\n"
