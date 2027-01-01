"""Music while the game is played: Spotify and Apple Music through their own Mac apps, in the background.

The apps are opened hidden and without coming to the front, and told by AppleScript to play a playlist of songs from
the old FIFA games; what is playing is read the same way. macOS asks once whether BRFut may control the app.
YouTube Music has no Mac app: BRFut's own window plays its site (packaging/macos/MusicPlayer.swift) and this
module only gives its playlist.
Each service has a playlist of its own to begin with (SERVICES); the user may choose another by its link, or one of his
library in Music (`look`, `library`). The page keeps that choice and sends it when the music starts.

Nothing here touches the game or its lock. All the talking to the apps happens in one thread; the page reads the last
known state (web/static/music.js).
"""
from __future__ import annotations

import html
import json
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

SPOTIFY = "5e3EE9WQwYkzAX223wI2wA"
YOUTUBE = "PL7cYcag24D04KK7GD4raNUWnEXQjzqgup"
APPLE = "fifa-17-soundtrack/pl.c45db750c0044720b60fd05a77ca02a1"
# a song of the YouTube playlist to begin with: one of these by chance, then on through the list
YOUTUBE_FIRST = ["UtF6Jej8yb4", "w869Avr_fXI", "Hy_xJRbTq2Q", "w5tWYmIOWGk", "fe4EK4HSPkI", "e8xni3EcIbc", "CfihYWRWRTQ",
                 "IyVPyKrx0Xo", "TW9uj83Vq-0", "1prhCWO_518", "IVzyErnSnFI", "OeNNfS0ZTnU", "SSbBvKaM6sk", "IPKAwJKGSDc"]
SERVICES = {
    "spotify": {"name": "Spotify", "playlist": "Best FIFA songs of all time", "by": "FIFA NOSTALGIA",
                "url": f"https://open.spotify.com/playlist/{SPOTIFY}", "bundle": "com.spotify.client", "app": "Spotify",
                "get": "https://www.spotify.com/download/mac/"},
    "youtube": {"name": "YouTube Music", "playlist": "FIFA Nostalgia", "by": "FIFA Nostalgia",
                "url": f"https://music.youtube.com/playlist?list={YOUTUBE}", "list": YOUTUBE, "first": YOUTUBE_FIRST},
    "apple": {"name": "Apple Music", "playlist": "FIFA 17 Soundtrack", "by": "EA Music",
              "url": f"https://music.apple.com/us/playlist/{APPLE}", "bundle": "com.apple.Music", "app": "Music"},
}
SEP = "\x1f"


class ScriptError(Exception):
    pass


def osascript(source: str, *args: str, timeout: float = 15) -> str:
    """Runs an AppleScript; what comes from outside goes in as arguments, never into the source."""
    try:
        r = subprocess.run(["/usr/bin/osascript", "-e", source, *args], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ScriptError("timeout")
    except OSError as e:
        raise ScriptError(str(e))
    if r.returncode:
        raise ScriptError(r.stderr.strip())
    return r.stdout.rstrip("\n")


def installed(service: str) -> bool:
    s = SERVICES[service]
    if "bundle" not in s:
        return True
    if sys.platform != "darwin":
        return False
    try:                                    # asking for its path in AppleScript would open the app; this does not
        r = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e",
                            'ObjC.import("AppKit"); !$.NSWorkspace.sharedWorkspace.URLForApplicationWithBundleIdentifier('
                            f'"{s["bundle"]}").isNil()'], capture_output=True, text=True, timeout=10)
        return r.stdout.strip() == "true"
    except (OSError, subprocess.SubprocessError):
        return False


def _open_hidden(service: str):
    """The app opens in the background: not in front (-g) and hidden (-j)."""
    subprocess.run(["/usr/bin/open", "-g", "-j", "-b", SERVICES[service]["bundle"]], capture_output=True, timeout=20)


_STATUS = {
    "spotify": f'''if application id "com.spotify.client" is not running then return "off"
tell application "Spotify"
  set s to player state as text
  if s is "stopped" then return "stopped"
  set t to current track
  return s & (character id 31) & (id of t) & (character id 31) & (name of t) & (character id 31) & (artist of t)
end tell''',
    "apple": '''if application id "com.apple.Music" is not running then return "off"
tell application "Music"
  set s to player state as text
  if s is "stopped" then return "stopped"
  set t to current track
  return s & (character id 31) & (persistent ID of t) & (character id 31) & (name of t) & (character id 31) & (artist of t)
end tell''',
}
_PLAY = {
    "spotify": '''on run argv
tell application "Spotify"
  set shuffling to true
  play track (item 1 of argv)
end tell
end run''',
    "apple": '''on run argv
tell application "Music"
  set shuffle enabled to true
  play playlist (item 1 of argv)
end tell
end run''',
}
_DO = {"pause": "pause", "play": "play", "next": "next track", "previous": "previous track"}
_LISTS = '''tell application "Music" to set n to name of playlists
set AppleScript's text item delimiters to character id 31
return n as text'''
# the user's own playlists: not the library itself, its folders or what Music keeps by itself
_LIBRARY = '''tell application "Music"
  set n to name of playlists
  set k to special kind of playlists
  set c to class of playlists
end tell
set out to {}
repeat with i from 1 to count of n
  using terms from application "Music"
    if item i of k is none and item i of c is not library playlist then set end of out to item i of n
  end using terms from
end repeat
set AppleScript's text item delimiters to character id 31
return out as text'''


# ---- another playlist, chosen by the user
_ID = {"spotify": r"[A-Za-z0-9]{22}", "youtube": r"[\w-]{10,80}", "apple": r"pl\.[\w.-]{4,90}"}
_LINK = {
    "spotify": re.compile(rf"(?:https?://)?open\.spotify\.com/(?:intl-[\w-]+/)?(?:embed/)?(playlist|album)/({_ID['spotify']})(?![A-Za-z0-9])"),
    "youtube": re.compile(rf"(?:https?://)?(?:(?:music|www|m)\.)?(?:youtube\.com|youtu\.be)/\S*[?&]()list=({_ID['youtube']})"),
    "apple": re.compile(rf"(?:https?|music)://(?:embed\.)?music\.apple\.com/((?:[a-z]{{2}}/)?playlist/(?:[^/?#\s]+/)?)({_ID['apple']})"),
}
ERRORS = {"link": "This is not the link of a playlist of this service.",
          "unknown": "No playlist was found at this link. A private one has to be made public first.",
          "offline": "The link could not be checked. Look at your internet connection and try again.",
          "library": "Your playlists could not be read from Music."}


def _page(url: str) -> str | None:
    """A page's text; None when the site has no such page."""
    try:
        r = subprocess.run(["/usr/bin/curl", "-sL", "--max-time", "12", "--proto", "=https", "--proto-redir", "=https", "-A", "Mozilla/5.0",
                            "-w", "\n%{http_code}", "--", url], capture_output=True, text=True, errors="replace", timeout=20)
    except (OSError, subprocess.SubprocessError):
        raise ValueError(ERRORS["offline"])
    text, _, code = r.stdout.rpartition("\n")
    if r.returncode or not code.isdigit() or int(code) >= 500 or code == "429":
        raise ValueError(ERRORS["offline"])
    return text if code == "200" else None


def look(service: str, link: str) -> dict:
    """The playlist at a link: {"playlist": its name, "by", "url", and what is needed to play it}. ValueError: why not."""
    link = (link or "").strip()
    if service == "spotify":                                # "spotify:playlist:..." is a link too
        link = re.sub(r"^spotify:(playlist|album):", r"https://open.spotify.com/\1/", link)
    m = _LINK[service].match(link)
    if not m:
        raise ValueError(ERRORS["link"])
    kind, key = m.groups()
    if service == "spotify":
        url = f"https://open.spotify.com/{kind}/{key}"
        text = _page(f"https://open.spotify.com/oembed?url={url}")
        try:
            name = json.loads(text)["title"] if text else None
        except (ValueError, KeyError, TypeError):
            name = None
        found = {"playlist": name, "by": "", "url": url, "uri": f"spotify:{kind}:{key}"}
    elif service == "youtube":                              # its feed: the name, who made it and the first 15 songs
        head, *songs = (_page(f"https://www.youtube.com/feeds/videos.xml?playlist_id={key}") or "").split("<entry>")
        name, by = re.search(r"<title>(.*?)</title>", head), re.search(r"<name>(.*?)</name>", head)
        first = [v.group(1) for v in (re.search(r"<yt:videoId>([\w-]{11})</yt:videoId>", x) for x in songs) if v]
        found = {"playlist": html.unescape(name.group(1)) if name else None, "by": html.unescape(by.group(1)) if by else "",
                 "url": f"https://music.youtube.com/playlist?list={key}", "list": key, "first": first}
    else:
        url = f"https://music.apple.com/{kind if kind[2:3] == '/' else 'us/' + kind}{key}"
        # Apple's own playlists are called differently in each language, and Music finds them by their name alone
        with ThreadPoolExecutor(4) as pool:
            pages = list(pool.map(_page, [url, url + "?l=en-GB", url + "?l=pt-BR", url + "?l=es-MX"]))
        names = [html.unescape(m.group(1)) for m in (re.search(r'<meta name="apple:title" content="([^"]*)"', t or "") for t in pages) if m]
        found = {"playlist": names[0] if names else None, "by": "", "url": url, "names": list(dict.fromkeys(names))}
    if not found["playlist"]:
        raise ValueError(ERRORS["unknown"])
    return found


def library() -> list:
    """The names of the user's playlists in Music, which opens hidden when it is closed."""
    try:
        _open_hidden("apple")
        end = time.time() + 40
        while True:
            try:
                names = osascript(_LIBRARY, timeout=120).split(SEP)
                return sorted({n for n in names if n.strip()}, key=str.casefold)
            except ScriptError as e:                        # it is still opening
                if "-1743" in str(e) or "-1744" in str(e) or time.time() > end:
                    raise
            time.sleep(1.5)
    except (ScriptError, OSError, subprocess.SubprocessError):
        raise ValueError(ERRORS["library"])


def _plain(name: str) -> str:
    return name.replace("\u2019", "'").strip().casefold()


def own(service: str, chosen) -> dict | None:
    """The user's choice as the page sent it, when it can be played; otherwise the service's own playlist plays."""
    if not isinstance(chosen, dict):
        return None
    if service == "spotify":
        uri = str(chosen.get("uri") or "")
        return {"uri": uri} if re.fullmatch(rf"spotify:(playlist|album):{_ID['spotify']}", uri) else None
    name, url = chosen.get("playlist"), str(chosen.get("url") or "")
    if not isinstance(name, str) or not name.strip():
        return None
    more = chosen.get("names")
    return {"names": {_plain(n) for n in [name, *(more if isinstance(more, list) else [])] if isinstance(n, str)},
            "url": url if _LINK["apple"].fullmatch(url) else ""}


class Player:
    """The one player of this server. `state` is replaced whole, so reading it needs no lock."""

    def __init__(self):
        self.service = None                 # "spotify" or "apple" while connected
        self.chosen = None                  # the user's own playlist (see `own`); None: the service's
        self.started = False                # this server made it play: it stops it on quitting
        self.state = {"status": "off"}
        self._have = {}                     # service -> its app is on this Mac
        self._serial = 0                    # the current connection; an older thread stops when it changes
        self._lock = threading.Lock()       # one script at a time

    def services(self) -> list:
        out = []
        for k, s in SERVICES.items():
            if not self._have.get(k):       # an app installed meanwhile is found without restarting
                self._have[k] = installed(k)
            out.append({"id": k, "available": self._have[k], **{x: s[x] for x in ("name", "playlist", "by", "url", "list", "first", "get") if x in s}})
        return out

    def start(self, service: str, connect: bool = False, chosen: dict | None = None):
        """Plays the service's playlist, or the one chosen, in the background. `connect`: the user has just asked for
        it, so a step that needs him may show itself."""
        if service not in _PLAY:
            raise ValueError(service)
        if self.service and self.service != service:
            self.quit()
        self._serial += 1
        self.service, self.chosen = service, own(service, chosen)
        self.state = {"status": "starting"}
        threading.Thread(target=self._work, args=(self._serial, service, connect, self.chosen), daemon=True).start()

    def do(self, what: str):
        """pause, play, next, previous."""
        service = self.service
        if service and what in _DO:
            threading.Thread(target=self._command, args=(service, what), daemon=True).start()

    def quit(self):
        """Disconnects; the music this server started stops."""
        service, started = self.service, self.started
        self._serial += 1
        self.service, self.started, self.state = None, False, {"status": "off"}
        if service and started:
            try:
                app, bundle = SERVICES[service]["app"], SERVICES[service]["bundle"]
                osascript(f'if application id "{bundle}" is running then tell application "{app}" to pause', timeout=5)
            except ScriptError:
                pass

    # ---- the thread
    def _command(self, service, what):
        try:
            with self._lock:
                osascript(f'tell application "{SERVICES[service]["app"]}" to {_DO[what]}')
        except ScriptError as e:
            self._failed(self._serial, e)

    def _failed(self, serial, e):
        if serial != self._serial:
            return
        text = str(e)
        self.state = {"status": "denied" if "-1743" in text or "-1744" in text else "error", "detail": text[-200:]}

    def _work(self, serial, service, connect, chosen):
        try:
            if not installed(service):
                self.state = {"status": "missing"}
                return
            _open_hidden(service)
            if service == "spotify":
                target = chosen["uri"] if chosen else f"spotify:playlist:{SPOTIFY}"
            else:
                target = self._apple_list(serial, connect, chosen)
            if target is None:
                return
            self._play(serial, service, target)
            while serial == self._serial:
                with self._lock:
                    got = osascript(_STATUS[service])
                if serial != self._serial:
                    return
                self.state = parse(got)
                time.sleep(2.5)
        except (ScriptError, subprocess.SubprocessError, OSError) as e:
            self._failed(serial, e)

    def _play(self, serial, service, target):
        """An app that has just been opened needs some seconds before it obeys."""
        end = time.time() + 45
        while serial == self._serial:
            try:
                with self._lock:                 # the first time, macOS asks the user for permission: wait for him
                    osascript(_PLAY[service], target, timeout=120)
                self.started = True
                time.sleep(1.5)
                if parse(osascript(_STATUS[service]))["status"] == "playing":
                    return
            except ScriptError as e:
                if "-1743" in str(e) or time.time() > end:
                    raise
            if time.time() > end:
                return
            time.sleep(1.5)

    def _apple_list(self, serial, connect, chosen=None):
        """Music can only be told to play what is in the library: the playlist chosen, by one of its names, or one there with
        FIFA in its name, one called nostalgia first. When there is none and the user is connecting, its page opens in
        Music for him to add it."""
        wanted = (lambda n: _plain(n) in chosen["names"]) if chosen else (lambda n: "fifa" in n.lower())
        shown, end = False, time.time() + 900
        while serial == self._serial:
            try:
                with self._lock:
                    names = [x for x in osascript(_LISTS, timeout=120).split(SEP) if wanted(x)]
            except ScriptError as e:
                if "-1743" in str(e) or time.time() > end:
                    raise
                names = None                      # Music is still opening
            if names:
                return next((n for n in names if "nostalg" in n.lower()), names[0])
            if names is not None and chosen and not chosen["url"]:
                self.state = {"status": "gone"}       # it was taken from the library, and is no longer there
                return None
            if names is not None:
                self.state = {"status": "add"}
                if not connect or time.time() > end:
                    return None
                if not shown:
                    shown = True
                    page = "music://" + chosen["url"].split("://", 1)[1] if chosen else f"music://music.apple.com/{_storefront()}/playlist/{APPLE}"
                    subprocess.run(["/usr/bin/open", page], capture_output=True, timeout=20)
            time.sleep(4)
        return None


def _storefront() -> str:
    """The country of the user's Mac, as Apple Music's addresses write it."""
    try:
        got = subprocess.run(["/usr/bin/defaults", "read", "-g", "AppleLocale"], capture_output=True, text=True, timeout=5).stdout
        code = got.strip().split("@")[0].replace("-", "_").split("_")[-1].lower()
        return code if len(code) == 2 and code.isalpha() else "us"
    except (OSError, subprocess.SubprocessError):
        return "us"


def parse(text: str) -> dict:
    """{"status": playing / paused / stopped / off, "track": {"id", "title", "artist"} or None}; an advertisement has no track."""
    parts = text.split(SEP)
    status = parts[0] if parts[0] in ("playing", "paused", "stopped", "off") else "paused"
    track = None
    if len(parts) == 4 and parts[2] and not parts[1].startswith("spotify:ad"):
        track = {"id": parts[1], "title": parts[2], "artist": parts[3]}
    return {"status": status, "track": track}


PLAYER = Player()


def get() -> dict:
    return {"service": PLAYER.service, **PLAYER.state}


def post(body: dict) -> dict:
    what = body.get("do")
    if what in ("connect", "start"):
        PLAYER.start(body.get("service"), connect=what == "connect", chosen=body.get("playlist"))
    elif what in ("look", "library"):
        try:
            return {"found": look(body.get("service"), body.get("link"))} if what == "look" else {"names": library()}
        except ValueError as e:
            return {"error": str(e)}
    elif what == "disconnect":
        PLAYER.quit()
    else:
        PLAYER.do(what)
    return get()
