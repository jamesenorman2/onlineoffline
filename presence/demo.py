"""Fills a database with SIMULATED presence data so the dashboard can be tried
without Microsoft 365 access. The dashboard labels such data as simulated."""
import random
import time

PEOPLE = ["Alex Morgan", "Priya Shah", "Tom Becker", "Lena Novak", "Sam Okafor", "Chris Doyle"]


def generate(store, days=14, step=120, seed=7):
    rng = random.Random(seed)
    now = time.time()
    day0 = now - days * 86400
    day0 -= day0 % 86400  # midnight UTC
    store.upsert_user("__demo__", "__demo__", "__demo__")  # marker row
    for i, name in enumerate(PEOPLE):
        uid = f"demo-{i}"
        store.upsert_user(uid, name.lower().replace(" ", ".") + "@example.com", name)
        start_h = rng.uniform(7.0, 9.5)
        for d in range(days + 1):
            base = day0 + d * 86400
            weekday = time.gmtime(base).tm_wday < 5
            on = base + (start_h + rng.uniform(-0.5, 0.5)) * 3600
            off = on + rng.uniform(7.5, 9.5) * 3600
            if not weekday or rng.random() < 0.06:
                on = off = None  # weekend or day off
            state = "Offline"
            t = base
            while t < min(base + 86400, now):
                if on and on <= t < off:
                    lunch = on + 4 * 3600 <= t < on + 4.75 * 3600
                    r = rng.random()
                    if lunch:
                        state = "Away" if r < 0.9 else state
                    elif r < 0.10:
                        state = rng.choice(["Available", "Busy", "Busy", "Away", "BeRightBack", "DoNotDisturb"])
                    elif state in ("Offline", "Away") and r < 0.5:
                        state = "Available"
                else:
                    state = "Offline"
                store.record(uid, state, None, t, max_gap=step * 2.5)
                t += step
