"""Which Portuguese and Indonesian accounts may post (28 Dec 2026). The same file is in the 3 news repos, the 3 reels
repos and Newsdesk: change one, copy it to all.

The setting is world_news/pt_id_accounts.yml, one line per account: off / weekly / daily. English, Spanish and channels
outside Australia / World / Europe always pass without reading anything. If the setting can't be read, PT and ID post nothing.

  allowed("youtube", "world", "id", "weekly")   may this account post this kind of video?
  any_allowed("world", "id", "daily")           may any of its 3 platforms?
  python pt_id.py gate world id daily           in a workflow: marks the paused platforms as done (GITHUB_ENV)
In a workflow an unreadable setting stops the run with an error: the bot starts it again an hour later, then tells Fer.
"""
import os
import re
import sys
import time
import urllib.request

URL = "https://raw.githubusercontent.com/fervaldies/world_news/main/pt_id_accounts.yml"
PLATFORMS = ("youtube", "instagram", "facebook")
CHANNELS = ("australia", "world", "europe")
LANGS = ("pt", "id")
KEEP_S = 300
_seen = {"t": 0.0, "d": None, "text": None}


def parse(text):
    out = {}
    for line in str(text).splitlines():
        m = re.match(r"\s*(youtube|instagram|facebook)\s+(australia|world|europe)\s+(pt|id)\s*:\s*[\"']?(\w+)", line.lower())
        if m and m.group(4) in ("off", "weekly", "daily"):
            out[m.group(1, 2, 3)] = m.group(4)
    return out


def _read():
    path = os.environ.get("PT_ID_FILE")                 # tests, and the steps after the gate (see gate)
    if path:
        with open(path, encoding="utf-8") as f:
            return f.read()
    for wait in (2, 5, 15, None):
        try:
            with urllib.request.urlopen(URL, timeout=20) as r:
                return r.read().decode("utf-8")
        except Exception:
            if wait is None:
                raise
            time.sleep(wait)


def settings():
    if _seen["d"] is None or time.time() - _seen["t"] > KEEP_S:
        try:
            text = _read()
            _seen["d"], _seen["text"] = parse(text), text
            if not _seen["d"]:
                raise ValueError("no accounts in it")
        except Exception as e:
            print(f"⚠️ pt_id_accounts.yml can't be read ({type(e).__name__}): PT and ID post nothing now")
            _seen["d"], _seen["text"] = {}, None
        _seen["t"] = time.time()
    return _seen["d"]


def allowed(platform, channel, lang, kind="daily", trial=False):
    if lang not in LANGS or channel not in CHANNELS:
        return True
    state = settings().get((platform, channel, lang), "off")
    return state == "daily" or (state == "weekly" and kind == "weekly" and not trial)


def any_allowed(channel, lang, kind="daily"):
    return any(allowed(p, channel, lang, kind) for p in PLATFORMS)


def gate(channel, lang, kind):
    """The workflows skip a platform whose *_DONE is true. Instagram and Facebook share one step, so IG_DONE only when
    both are off (upload_instagram.py leaves out the one that is off)."""
    if not settings():
        raise SystemExit("❌ The on/off setting can't be read: nothing is made or posted now.")
    copy = os.path.join(os.environ.get("RUNNER_TEMP") or os.path.dirname(os.environ["GITHUB_ENV"]), "pt_id_accounts.yml")
    with open(copy, "w", encoding="utf-8") as f:                 # the upload steps use this copy, not a second download
        f.write(_seen["text"])
    on = {p: allowed(p, channel, lang, kind) for p in PLATFORMS}
    yt = os.environ.get("YT_DONE") == "true" or not on["youtube"]
    ig = os.environ.get("IG_DONE") == "true" or not (on["instagram"] or on["facebook"])
    env = {"YT_DONE": yt, "IG_DONE": ig, "MAIN_DONE": yt and ig, "ALL_DONE": yt and ig, "PAUSED": not any(on.values())}
    with open(os.environ["GITHUB_ENV"], "a") as f:
        f.writelines(f"{k}={str(v).lower()}\n" for k, v in env.items())
        f.write(f"PT_ID_FILE={copy}\n")
    print(f"{channel} {lang} {kind}: " + " · ".join(f"{p} {'on' if v else 'off'}" for p, v in on.items()))


if __name__ == "__main__":
    if sys.argv[1:2] == ["gate"]:
        gate(*sys.argv[2:5])
