"""My Story told by the local model: the archive's chapters (fm/story.py) retold in the manager's own voice.

The local model is Qwen 2.5 3B through Ollama (~/.local/ollama, model qwen2.5:3b), started on demand. On this Mac's
CPU it writes about 25 words a second, and a model that small invents things when it retells a paragraph dense with
facts (a stadium of the wrong club, a record it never set, two rivalries merged into one). So it works on small
pieces, one or two sentences of the archive at a time, and every piece is checked before it is kept:
  * every number of the archive's sentences is in the retelling, and no other number;
  * every capitalised name in the retelling (not opening a sentence) is in the archive's sentences or in this
    chapter's heading;
  * no superlative about records ("all-time", "ever", "record") and no "all of them" that the archive did not say;
  * it is not much longer than three times the archive's sentences.
A piece that fails three tries keeps the archive's own words, turned into the first person (first_person), so the
book always reads in one voice and its facts are always the archive's.

The retellings are kept in saves/narration.json, keyed by the archive's text, so each piece is written once (a
chapter still being written gets new pieces as the season goes on). A background thread does the writing; the page
shows the first-person archive text until a piece is ready (narrate(story) adds "told" paragraphs and a status).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import threading
import time
import traceback
import urllib.request
from pathlib import Path

OLLAMA = Path.home() / ".local" / "ollama" / "ollama"
URL = "http://127.0.0.1:11434"
MODEL = "qwen2.5:3b"
VERSION = 3
CACHE = Path(__file__).resolve().parents[1] / "saves" / "narration.json"
TRIES = 4
CHUNK = 260                  # characters of archive text per piece (one or two sentences)

SYSTEM = ("You ghostwrite the memoir of {name}, a football manager. You get one or two sentences of archive notes. "
          "Rewrite them as part of his memoir, in the first person (I, my, we), in warm, vivid, reflective prose. Rules: "
          "keep every fact, with names, scores, numbers, years and competitions written exactly as in the notes; add no "
          "facts: no other matches, players, people, stadiums, places, numbers, records or quotes. Keep what the notes say "
          "happened: a defeat stays a defeat, 'so far' stays unfinished, a departure stays a departure. A feeling or a "
          "reflection is welcome, a new fact is not. Do not open with 'I remember' or 'I recall'. Two to four "
          "sentences. Answer with the text only.")
ALLOWED_CAPS = {"I", "I'm", "I'd", "I've", "I'll", "We", "My", "Our", "The", "A", "An", "It", "That", "This", "There",
                "Those", "These", "Every", "Each", "In", "On", "At", "And", "But", "So", "Yet", "For", "With", "When",
                "What", "Who", "How", "Then", "Now", "Even", "Still", "Looking", "Back", "Today", "No", "Yes", "Of"}
# what a sentence of the archive says happened, and the words a retelling must keep for it
MEANING = [(re.compile(r"\bdefeat|\blost\b"), re.compile(r"defeat|\blost\b|\bloss|beaten|\bfell\b|\bfall")),
           (re.compile(r"\bso far\b"), re.compile(r"so far|\byet\b|\bstill\b|until now|for now|unfinished")),
           (re.compile(r"\bresigned\b"), re.compile(r"resign")),
           (re.compile(r"\bdismissed\b|ran out of patience"), re.compile(r"dismiss|sack|fired|let me go|patience")),
           (re.compile(r"\bleft\b|came calling"), re.compile(r"\bleft\b|\bleave|depart|moved on|came calling|farewell|goodbye")),
           (re.compile(r"\bsecond tier\b"), re.compile(r"second")),
           (re.compile(r"\bfinals?\b"), re.compile(r"\bfinals?\b"))]
# football facts a retelling may only state when the archive's sentences do
FACTS = [r"\bnever\b", r"\bpromot", r"\brelegat", r"\bundefeated\b|\bunbeaten\b", r"\brecords?\b", r"hat-?trick",
         r"\binjur", r"\bsack", r"\btitles?\b", r"\btroph", r"\bcaptain", r"\bderby\b", r"\bstadium\b", r"\bground\b",
         r"\bfirst (?:match|game)\b", r"\blast defeat\b", r"\brise from\b", r"\bmost (?:crucial|important|valuable)\b",
         r"\bnew leadership\b", r"\bmy debut\b", r"\bacademy\b", r"\bdressing room\b", r"\bbudget\b|\bcosts?\b",
         r"\brevelation at\b", r"\btop scorer\b|\bleading (?:scorer|marksman)\b", r"\bderbies\b", r"\bfans? chant"]
FACTS = [re.compile(x, re.I) for x in FACTS]
MONTHS = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\b")
LEAK = re.compile(r"chapter of the memoir|archive notes|\bnotes\b|ghostwrit|about my time (?:at|with)|opening lines", re.I)
CHAMPION = re.compile(r"\bchampions?\b|\bcrowned\b", re.I)
BANNED = re.compile(r"\ball[- ]time\b|\bever\b|\brecord[- ]breaking\b|\ball of them\b|\ball in finals\b|\bunbeaten\b",
                    re.I)

_lock = threading.Lock()
_queue: list = []
_queued: set = set()
_state = {"worker": None, "server": None, "error": None, "busy": None}
_cache: dict | None = None


# ------------------------------------------------------------------------------------------------ the text
def first_person(text: str, name: str) -> str:
    """The archive's third person turned into the manager's first person."""
    surname = name.split()[-1]
    t = text.replace("his first steps", "\0FS\0")            # a youngster's first steps are his own
    t = t.replace(f"{name}'s", "my").replace(f"{surname}'s", "my")
    for who in (re.escape(name), re.escape(surname)):
        t = re.sub(rf"\b(for|against|to|with|by|of|under|beside|than) {who}\b", r"\1 me", t)
        t = re.sub(rf"(^|[.:;!?]\s+){who}\b", r"\1I", t)
        t = re.sub(rf"\b{who}\b", "I", t)
    t = re.sub(r"\bHis\b", "My", t)
    t = re.sub(r"\bhis\b", "my", t)
    t = re.sub(r"\bHe\b", "I", t)
    t = re.sub(r"\bhe\b", "I", t)
    t = re.sub(r"\bhimself\b", "myself", t)
    t = re.sub(r"\bhim\b", "me", t)
    for a, b in (("I has", "I have"), ("I is", "I am"), ("I does", "I do"), ("I was dismissed", "I was dismissed")):
        t = t.replace(a, b)
    return t.replace("\0FS\0", "his first steps")


def _sentences(p: str) -> list:
    out, cur = [], ""
    for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9“\"‘'])", p.strip()):
        if cur and len(cur) + len(s) > CHUNK:
            out.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        out.append(cur)
    return out


def _numbers(s: str) -> list:
    return sorted(re.findall(r"\d+(?:[.,]\d+)?", s.replace("–", " ").replace("-", " ")))


def _caps(s: str) -> set:
    out = set()
    for sent in re.split(r"(?<=[.!?:;])\s+", s):
        words = re.findall(r"[A-Za-zÀ-ÿ’'][\wÀ-ÿ’'.-]*", sent)
        for i, w in enumerate(words):
            w = w.strip(".’'")
            if i and w[:1].isupper() and w not in ALLOWED_CAPS:
                out.add(w)
    return out


def check(src: str, out: str, heading: str) -> str | None:
    """Why a retelling is refused (None: it is kept)."""
    if not out or len(out) > 3 * len(src) + 220:
        return "length"
    if _numbers(src) != _numbers(out):
        a, b = set(_numbers(src)), set(_numbers(out))
        if a - b:
            return f"lost {sorted(a - b)}"
        if b - a:
            return f"added {sorted(b - a)}"
    known = src + " " + heading
    words = set(re.findall(r"[\wÀ-ÿ’'.-]+", known))
    extra = [w for w in _caps(out) if w not in words and w.lower() not in known.lower()]
    if extra:
        return f"new names {extra}"
    m = BANNED.search(out)
    if m and not BANNED.search(src):
        return f"claims '{m.group(0)}'"
    for f in FACTS:
        m = f.search(out)
        if m and not f.search(src):
            return f"states '{m.group(0)}'"
    if sorted(set(MONTHS.findall(src))) != sorted(set(MONTHS.findall(out))):
        return "months"
    if LEAK.search(out) and not LEAK.search(src):
        return "leaks the prompt"
    lo, so = src.lower(), out.lower()
    for need, keep in MEANING:
        if need.search(lo) and not keep.search(so):
            return f"lost the meaning of '{need.pattern}'"
    if CHAMPION.search(out) and not re.search(r"champion|top of|won the|winners", lo) and not (
            "1st place" in lo and "so far" not in lo):
        return "claims a title"
    return None


# ------------------------------------------------------------------------------------------------ the model
def _get(path: str, timeout: float = 1.5):
    with urllib.request.urlopen(URL + path, timeout=timeout) as r:
        return json.load(r)


def available() -> bool:
    try:
        _get("/api/tags")
        return True
    except Exception:
        return False


def start_server() -> bool:
    """Ollama, if it is not running (it stays up after BRFut closes; it frees the model after five idle minutes)."""
    if available():
        return True
    if not OLLAMA.exists():
        _state["error"] = "Ollama is not installed in ~/.local/ollama"
        return False
    if _state["server"] is None or _state["server"].poll() is not None:
        _state["server"] = subprocess.Popen([str(OLLAMA), "serve"], stdout=subprocess.DEVNULL,
                                            stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(40):
        time.sleep(0.5)
        if available():
            return True
    _state["error"] = "the local model did not start"
    return False


def _ask(name: str, heading: str, src: str, seed: int, before: str = "") -> str:
    ctx = f"{heading}\n\nThe text just before (do not repeat it): {before}\n\n" if before else f"{heading}\n\n"
    body = {"model": MODEL, "stream": False,
            "options": {"temperature": 0.35, "num_ctx": 2048, "num_predict": 320, "seed": seed},
            "messages": [{"role": "system", "content": SYSTEM.format(name=name)},
                         {"role": "user", "content": f"{ctx}Notes:\n{src}"}]}
    req = urllib.request.Request(URL + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        out = json.load(r)["message"]["content"].strip()
    return re.sub(r"^(Memoir|Notes|Rewrite)\s*:\s*", "", out).strip().strip('"')


# ------------------------------------------------------------------------------------------------ the cache
def _load() -> dict:
    global _cache
    if _cache is None:
        try:
            _cache = json.loads(CACHE.read_text())
        except Exception:
            _cache = {}
    return _cache


def _save():
    tmp = CACHE.with_suffix(".part")
    tmp.write_text(json.dumps(_cache, ensure_ascii=False))
    os.replace(tmp, CACHE)


def _key(name: str, src: str) -> str:
    return hashlib.sha1(f"{VERSION}|{MODEL}|{name}|{src}".encode()).hexdigest()[:20]


def _work():
    while True:
        with _lock:
            if not _queue:
                _state["worker"] = None
                _state["busy"] = None
                return
            name, heading, src, before = _queue.pop(0)
        k = _key(name, src)
        if k in _load():
            continue
        _state["busy"] = heading
        if not start_server():
            with _lock:
                _queue.clear()
                _queued.clear()
                _state["worker"] = None
            return
        text, why = None, []
        for t in range(TRIES):
            try:
                out = _ask(name, heading, first_person(src, name), seed=t + 1)   # (no text before: it copies its facts)
            except Exception as e:
                why.append(f"error {e}")
                continue
            r = check(src, out, heading)
            if r is None:
                text = out
                break
            why.append(r)
        with _lock:
            _load()[k] = {"t": text or first_person(src, name), "llm": bool(text), "why": why[-3:]}
            _queued.discard(k)
            try:
                _save()
            except Exception:
                traceback.print_exc()


def _enqueue(items: list):
    with _lock:
        for name, heading, src, before in items:
            k = _key(name, src)
            if k not in _queued and k not in _load():
                _queued.add(k)
                _queue.append((name, heading, src, before))
        if _queue and _state["worker"] is None:
            _state["worker"] = threading.Thread(target=_work, daemon=True, name="narrator")
            _state["worker"].start()


# ------------------------------------------------------------------------------------------------ the page
def narrate(story: dict, start: bool = True) -> dict:
    """Adds "told" (the memoir's paragraphs) to each chapter and the foreword, and "narration": how far it is.
    Pieces not yet written read as the archive's words in the first person; the rest are queued, the current
    chapter last (it changes as the season goes on)."""
    name = story["name"]
    cache = _load()
    total = done = by_model = 0
    todo = []

    def tell(paras, heading):
        nonlocal total, done, by_model
        out = []
        before = ""
        for p in paras:
            bits = []
            for src in _sentences(p):
                total += 1
                hit = cache.get(_key(name, src))
                if hit:
                    done += 1
                    by_model += hit.get("llm", False)
                    bits.append(hit["t"])
                else:
                    todo.append((name, heading, src, before))
                    bits.append(first_person(src, name))
                before = src
            out.append(" ".join(bits))
        return out

    chapters = story["chapters"]
    order = [c for c in chapters if not c.get("current")] + [c for c in chapters if c.get("current")]
    for c in order:
        where = (c.get("club") or {}).get("name") or c.get("nation") or ""
        c["told"] = tell(c["paras"], f"About my time at {where}." if c.get("club") else f"About my time with {where}.")
    story["foreword_told"] = " ".join(tell([story["foreword"]], "The opening lines of my memoir.")) if story.get("foreword") else ""
    if start and todo:
        _enqueue(todo)
    story["narration"] = {"total": total, "done": done, "by_model": by_model, "pending": total - done,
                          "running": _state["worker"] is not None, "error": _state["error"], "model": MODEL}
    return story
