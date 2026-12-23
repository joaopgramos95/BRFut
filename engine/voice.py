"""Run the same memoir prompts and editorial checks through the browser's local model."""
import json
import re
from fm import narrator

pending = {}
original = narrator.narrate


def queue(items):
    pending.clear()
    for name, title, source, _ in items:
        pending[narrator._key(name, source)] = (name, title, source)


def narrate(story, start=True):
    pending.clear()
    result = original(story, start)
    result["narration"]["browser"] = True
    return result


def next_prompt():
    if not pending:
        return None
    key = next(iter(pending))
    name, title, source = pending[key]
    return {"key": key, "tries": narrator.TRIES, "messages": [
        {"role": "system", "content": narrator.SYSTEM.format(name=name)},
        {"role": "user", "content": f"{title}\n\nNotes:\n{narrator.first_person(source, name)}"}
    ]}


def check(body):
    key = body["key"]
    if key not in pending:
        return {"stale": True}
    name, title, source = pending[key]
    text = re.sub(r"^(Memoir|Notes|Rewrite)\s*:\s*", "", body["text"]).strip().strip('"')
    valid = bool(text) and narrator.check(source, text, title) is None
    if not valid and not body["last"]:
        return {"retry": True}
    pending.pop(key)
    narrator._load()[key] = {"t": text if valid else narrator.first_person(source, name), "llm": valid}
    narrator._save()
    return {"ok": True}


narrator.narrate = narrate
narrator._enqueue = queue

