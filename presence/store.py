"""SQLite storage. Presence is stored as intervals (one row per unchanged run)."""
import sqlite3
import threading
from collections import defaultdict

# Graph "availability" values grouped into four states for charting.
STATE_OF = {
    "Available": "available",
    "Busy": "busy", "DoNotDisturb": "busy",
    "Away": "away", "BeRightBack": "away", "AvailableIdle": "away", "BusyIdle": "away",
    "Offline": "offline", "PresenceUnknown": "offline", "OffWork": "offline",
}
STATES = ["available", "busy", "away", "offline"]
ONLINE_STATES = {"available", "busy"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY, upn TEXT, display_name TEXT
);
CREATE TABLE IF NOT EXISTS intervals (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id TEXT NOT NULL REFERENCES users(id),
  availability TEXT NOT NULL,
  activity TEXT,
  start_ts REAL NOT NULL,
  end_ts REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_intervals_user_time ON intervals(user_id, start_ts, end_ts);
"""


def state_of(availability):
    return STATE_OF.get(availability, "offline")


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        with self.lock:
            self.db.executescript(SCHEMA)

    def upsert_user(self, uid, upn, name):
        with self.lock, self.db:
            self.db.execute(
                "INSERT INTO users(id, upn, display_name) VALUES (?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET upn=excluded.upn, display_name=excluded.display_name",
                (uid, upn, name))

    def record(self, user_id, availability, activity, ts, max_gap):
        """Add one poll sample. Extends the previous run if it is recent enough."""
        with self.lock, self.db:
            last = self.db.execute(
                "SELECT id, availability, activity, end_ts FROM intervals "
                "WHERE user_id=? ORDER BY end_ts DESC, id DESC LIMIT 1", (user_id,)).fetchone()
            if last and ts - last["end_ts"] <= max_gap:
                self.db.execute("UPDATE intervals SET end_ts=? WHERE id=?", (ts, last["id"]))
                if last["availability"] == availability and last["activity"] == activity:
                    return
            self.db.execute(
                "INSERT INTO intervals(user_id, availability, activity, start_ts, end_ts) VALUES (?,?,?,?,?)",
                (user_id, availability, activity, ts, ts))

    def users(self):
        with self.lock:
            return [dict(r) for r in self.db.execute(
                "SELECT id, upn, display_name FROM users ORDER BY display_name")]

    def intervals(self, start, end):
        with self.lock:
            rows = self.db.execute(
                "SELECT user_id, availability, activity, start_ts, end_ts FROM intervals "
                "WHERE end_ts > ? AND start_ts < ? ORDER BY user_id, start_ts", (start, end)).fetchall()
        out = []
        for r in rows:
            s, e = max(r["start_ts"], start), min(r["end_ts"], end)
            if e > s:
                out.append({"user_id": r["user_id"], "availability": r["availability"],
                            "activity": r["activity"], "state": state_of(r["availability"]),
                            "start": s, "end": e})
        return out

    def summary(self, start, end, tz_offset_min=0):
        """Seconds per state per user, and online seconds per user per hour-of-day."""
        totals = defaultdict(lambda: dict.fromkeys(STATES, 0.0))
        hourly = defaultdict(lambda: [0.0] * 24)
        hourly_seen = defaultdict(lambda: [0.0] * 24)
        shift = tz_offset_min * 60
        for iv in self.intervals(start, end):
            uid, st = iv["user_id"], iv["state"]
            totals[uid][st] += iv["end"] - iv["start"]
            t = iv["start"]
            while t < iv["end"]:  # split interval at hour boundaries (local time)
                local = t + shift
                next_hour = (local // 3600 + 1) * 3600 - shift
                seg_end = min(next_hour, iv["end"])
                h = int((local % 86400) // 3600)
                hourly_seen[uid][h] += seg_end - t
                if st in ONLINE_STATES:
                    hourly[uid][h] += seg_end - t
                t = seg_end
        return {"totals": totals, "hourly_online": hourly, "hourly_observed": hourly_seen}
