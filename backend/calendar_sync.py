import json
import re
import time
import urllib.request
from datetime import datetime, date
import os
from backend.config import DATA_DIR, GOOGLE_CALENDAR_ICS_URL

CALENDAR_FILE = DATA_DIR / "calendar.json"

DEFAULT_EVENTS = [
    {"time": "09:00", "title": "Team Sync", "date": datetime.now().strftime("%Y-%m-%d")},
    {"time": "11:30", "title": "Product Review", "date": datetime.now().strftime("%Y-%m-%d")},
    {"time": "15:00", "title": "Strategy Planning", "date": datetime.now().strftime("%Y-%m-%d")},
    {"time": "17:00", "title": "Gym Session", "date": datetime.now().strftime("%Y-%m-%d")},
]

_ics_cache = {"timestamp": 0, "events": []}


def _load_local_events() -> list:
    if not CALENDAR_FILE.exists():
        with open(CALENDAR_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_EVENTS, f, indent=2, ensure_ascii=False)
        return list(DEFAULT_EVENTS)
    try:
        with open(CALENDAR_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return list(DEFAULT_EVENTS)


def _save_local_events(events: list) -> None:
    with open(CALENDAR_FILE, "w", encoding="utf-8") as f:
        json.dump(events, f, indent=2, ensure_ascii=False)


def _parse_ics_datetime(dt_raw: str):
    val = dt_raw.split(":")[-1].strip()
    try:
        if "T" in val:
            clean = val.replace("Z", "")[:15]
            dt = datetime.strptime(clean, "%Y%m%dT%H%M%S")
            if val.endswith("Z"):
                local_offset = time.localtime().tm_gmtoff
                dt = datetime.fromtimestamp(dt.timestamp() + local_offset)
            return dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M")
        else:
            dt = datetime.strptime(val[:8], "%Y%m%d")
            return dt.strftime("%Y-%m-%d"), "All Day"
    except Exception:
        return None, None


def _fetch_google_ics_events() -> list:
    if not GOOGLE_CALENDAR_ICS_URL:
        return []

    now_ts = time.time()
    if now_ts - _ics_cache["timestamp"] < 120 and _ics_cache["events"]:
        return _ics_cache["events"]

    try:
        req = urllib.request.Request(
            GOOGLE_CALENDAR_ICS_URL,
            headers={"User-Agent": "TONY-AI-Assistant/4.0"}
        )
        with urllib.request.urlopen(req, timeout=4.0) as resp:
            raw_ics = resp.read().decode("utf-8", errors="ignore")

        unfolded = re.sub(r"\r?\n[ \t]", "", raw_ics)
        blocks = unfolded.split("BEGIN:VEVENT")[1:]

        today_str = date.today().strftime("%Y-%m-%d")
        parsed_events = []

        for block in blocks:
            end_block = block.split("END:VEVENT")[0]
            summary_match = re.search(r"^SUMMARY(?:;[^:]*)?:(.*)$", end_block, re.MULTILINE)
            dtstart_match = re.search(r"^DTSTART(?:;[^:]*)?:(.*)$", end_block, re.MULTILINE)
            if not summary_match or not dtstart_match:
                continue

            title = summary_match.group(1).strip().replace("\,", ",")
            ev_date, ev_time = _parse_ics_datetime(dtstart_match.group(0))
            if ev_date and ev_date >= today_str:
                parsed_events.append({
                    "time": ev_time,
                    "title": title[:38],
                    "date": ev_date,
                    "source": "google"
                })

        parsed_events.sort(key=lambda x: (x["date"], x["time"]))
        _ics_cache["timestamp"] = now_ts
        _ics_cache["events"] = parsed_events[:8]
        return _ics_cache["events"]
    except Exception as e:
        print(f"[Google Calendar Sync Notice]: {e}")
        return _ics_cache["events"]


def get_calendar_events() -> list:
    google_events = _fetch_google_ics_events()
    local_events = _load_local_events()
    if google_events:
        custom = [e for e in local_events if e.get("custom")]
        combined = custom + google_events
        combined.sort(key=lambda x: x.get("time", "00:00"))
        return combined[:6]
    return local_events[:6]


def add_calendar_event(title: str, time_str: str = "10:00") -> str:
    """Adds a new event or meeting to the user's Calendar schedule on the HUD."""
    events = _load_local_events()
    events.append({
        "time": time_str,
        "title": title,
        "date": datetime.now().strftime("%Y-%m-%d"),
        "custom": True
    })
    events.sort(key=lambda x: x.get("time", "00:00"))
    _save_local_events(events)
    return f"Scheduled '{title}' at {time_str} on your calendar, Sir."


def get_today_schedule() -> str:
    """Reads out the user's calendar schedule and upcoming meetings for today."""
    events = get_calendar_events()
    if not events:
        return "You have no scheduled events on your calendar today, Sir."
    items = [f"{e['time']} - {e['title']}" for e in events[:4]]
    return "Here is your schedule, Sir: " + "; ".join(items) + "."
