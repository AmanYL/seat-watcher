#!/usr/bin/env python3
"""
Testudo seat watcher.

Checks UMD's public Schedule of Classes for open seats in the sections you
list below, and sends a push notification to your phone (via ntfy.sh) when a
section goes from 0 open seats to 1 or more.

Only uses the Python standard library, so there is nothing to install.
"""

import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# What to watch. Edit these if you want to track something else.
# ---------------------------------------------------------------------------
TERM = "202701"          # Spring 2027 (format: YYYY + 01 spring / 08 fall / 05 summer / 12 winter)
COURSE = "CMSC330"
SECTIONS = ["0101", "0102", "0103", "0105", "0106"]   # Anwar Mamat's sections

# ---------------------------------------------------------------------------
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
NTFY_SERVER = os.environ.get("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")

DEPT = re.match(r"[A-Z]+", COURSE).group(0)
URLS = [
    # The URL the Schedule of Classes uses to load a course's sections
    f"https://app.testudo.umd.edu/soc/{TERM}/sections?courseIds={COURSE}",
    # Fallback: the full course page
    f"https://app.testudo.umd.edu/soc/{TERM}/{DEPT}/{COURSE}",
]
PUBLIC_LINK = f"https://app.testudo.umd.edu/soc/{TERM}/{DEPT}/{COURSE}"


def fetch(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (seat-watcher; personal use, checks every 15 min)",
            "Accept": "text/html,application/xhtml+xml",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _num(pattern: str, chunk: str):
    m = re.search(pattern, chunk, re.S)
    return int(m.group(1)) if m else None


def parse_sections(html: str) -> dict:
    """Return {section_id: {"open": int, "total": int, "waitlist": int}}."""
    id_re = re.compile(r'class="[^"]*\bsection-id\b[^"]*"[^>]*>\s*(\d{4})\s*<')
    matches = list(id_re.finditer(html))
    result = {}
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(html)
        chunk = html[start:end]
        open_seats = _num(r'class="[^"]*\bopen-seats-count\b[^"]*"[^>]*>\s*(\d+)', chunk)
        total = _num(r'class="[^"]*\btotal-seats-count\b[^"]*"[^>]*>\s*(\d+)', chunk)
        waitlist = _num(r'class="[^"]*\bwaitlist-count\b[^"]*"[^>]*>\s*(\d+)', chunk)
        if open_seats is None:
            continue
        result[m.group(1)] = {"open": open_seats, "total": total, "waitlist": waitlist}
    return result


def get_seats() -> dict:
    last_err = None
    for url in URLS:
        try:
            seats = parse_sections(fetch(url))
            if seats:
                return seats
            last_err = f"no sections found at {url}"
        except Exception as e:  # network error, HTTP error, etc.
            last_err = f"{url}: {e}"
    raise RuntimeError(last_err)


def notify(title: str, message: str, priority: str = "default", tags: str = ""):
    if not NTFY_TOPIC:
        print(f"[no NTFY_TOPIC set, would have sent] {title}: {message}")
        return
    req = urllib.request.Request(
        f"{NTFY_SERVER}/{NTFY_TOPIC}",
        data=message.encode("utf-8"),
        method="POST",
        headers={
            "Title": title,
            "Priority": priority,
            "Tags": tags,
            "Click": PUBLIC_LINK,
        },
    )
    urllib.request.urlopen(req, timeout=30).read()
    print(f"Sent notification: {title}")


def load_state() -> dict:
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_state(state: dict):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2, sort_keys=True)
        f.write("\n")


def describe(sec: str, info: dict) -> str:
    wl = f", waitlist {info['waitlist']}" if info.get("waitlist") is not None else ""
    return f"{sec}: {info['open']} open / {info.get('total')}{wl}"


def main():
    state = load_state()
    first_run = "sections" not in state
    prev = state.get("sections", {})

    try:
        seats = get_seats()
    except Exception as e:
        print(f"Check failed: {e}", file=sys.stderr)
        # Tell you once, not every 15 minutes.
        if not state.get("error"):
            notify(f"{COURSE} watcher can't read Testudo",
                   f"It will keep retrying. Details: {e}", priority="low", tags="warning")
        state["error"] = str(e)
        save_state(state)
        return

    watched = {s: seats[s] for s in SECTIONS if s in seats}
    missing = [s for s in SECTIONS if s not in seats]
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(f"[{stamp}] " + " | ".join(describe(s, i) for s, i in watched.items()))
    if missing:
        print(f"Sections not listed on Testudo: {', '.join(missing)}")

    if state.get("error"):
        notify(f"{COURSE} watcher is working again", "Testudo is readable again.",
               priority="low", tags="white_check_mark")

    if first_run:
        summary = "\n".join(describe(s, i) for s, i in watched.items()) or "No watched sections found."
        notify(f"{COURSE} watcher is on",
               f"Checking every 15 min. Right now:\n{summary}", tags="eyes")

    newly_open = [s for s, i in watched.items()
                  if i["open"] > 0 and prev.get(s, {}).get("open", 0) == 0]
    if newly_open and not first_run:
        lines = "\n".join(describe(s, watched[s]) for s in newly_open)
        notify(f"SEAT OPEN in {COURSE}!",
               f"{lines}\nTap to open Testudo. Go register!",
               priority="urgent", tags="rotating_light")

    # Only rewrite the file when something meaningful changed, so the repo
    # doesn't get a commit every 15 minutes.
    new_state = {"sections": {s: {"open": i["open"], "waitlist": i.get("waitlist")}
                              for s, i in watched.items()}}
    if new_state != {k: v for k, v in state.items() if k == "sections"} or state.get("error"):
        save_state(new_state)


if __name__ == "__main__":
    main()
