"""Music while the game is played: Spotify and Apple Music through their own Mac apps, in the background.

The apps are opened hidden and without coming to the front, and told by AppleScript to play a playlist of songs from
the old FIFA games; what is playing is read the same way. macOS asks once whether BRFut may control the app.
YouTube Music has no Mac app: BRFut's own window plays its site (packaging/macos/MusicPlayer.swift) and this
module only gives its playlist.

Nothing here touches the game or its lock. All the talking to the apps happens in one thread; the page reads the last
known state (web/static/music.js).
"""
from __future__ import annotations

import subprocess
import sys
import threading
import time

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
_DO = {"pause": "pause", "play": "play", "next": "next track"}
_LISTS = '''tell application "Music" to set n to name of playlists
set AppleScript's text item delimiters to character id 31
return n as text'''


class Player:
    """The one player of this server. `state` is replaced whole, so reading it needs no lock."""

    def __init__(self):
        self.service = None                 # "spotify" or "apple" while connected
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

    def start(self, service: str, connect: bool = False):
        """Plays the service's playlist in the background. `connect`: the user has just asked for it, so a step that
        needs him may show itself."""
        if service not in _PLAY:
            raise ValueError(service)
        if self.service and self.service != service:
            self.quit()
        self._serial += 1
        self.service = service
        self.state = {"status": "starting"}
        threading.Thread(target=self._work, args=(self._serial, service, connect), daemon=True).start()

    def do(self, what: str):
        """pause, play, next."""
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
        self.state = {"status": "denied" if "-1743" in text or "-1744" in text else "error", "error": text[-200:]}

    def _work(self, serial, service, connect):
        try:
            if not installed(service):
                self.state = {"status": "missing"}
                return
            _open_hidden(service)
            target = f"spotify:playlist:{SPOTIFY}" if service == "spotify" else self._apple_list(serial, connect)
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

    def _apple_list(self, serial, connect):
        """Music can only be told to play what is in the library: a playlist there with FIFA in its name, one called
        nostalgia first. When there is none and the user is connecting, its page opens in Music for him to add it."""
        shown, end = False, time.time() + 900
        while serial == self._serial:
            try:
                with self._lock:
                    names = [x for x in osascript(_LISTS, timeout=120).split(SEP) if "fifa" in x.lower()]
            except ScriptError as e:
                if "-1743" in str(e) or time.time() > end:
                    raise
                names = None                      # Music is still opening
            if names:
                return next((n for n in names if "nostalg" in n.lower()), names[0])
            if names is not None:
                self.state = {"status": "add"}
                if not connect or time.time() > end:
                    return None
                if not shown:
                    shown = True
                    subprocess.run(["/usr/bin/open", f"music://music.apple.com/{_storefront()}/playlist/{APPLE}"], capture_output=True, timeout=20)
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
        PLAYER.start(body.get("service"), connect=what == "connect")
    elif what == "disconnect":
        PLAYER.quit()
    else:
        PLAYER.do(what)
    return get()
