"""Polls Graph presence on an interval and writes it to the store."""
import threading
import time
import traceback

from .graph import GraphClient


class Collector:
    def __init__(self, config, store, token_provider):
        self.cfg = config
        self.store = store
        self.graph = GraphClient(token_provider)
        self.interval = int(config.get("poll_interval_seconds", 60))
        self.user_ids = []
        self._stop = threading.Event()

    def resolve_users(self):
        ids = []
        for upn in self.cfg.get("users", []):
            try:
                u = self.graph.get_user(upn)
            except RuntimeError as e:
                print(f"  ! could not resolve {upn}: {e}")
                continue
            self.store.upsert_user(u["id"], u.get("userPrincipalName") or upn, u.get("displayName") or upn)
            ids.append(u["id"])
            print(f"  tracking {u.get('displayName')} <{upn}>")
        if not ids:
            raise SystemExit("No users could be resolved; check the 'users' list in config.json.")
        self.user_ids = ids

    def poll_once(self):
        ts = time.time()
        for p in self.graph.presences(self.user_ids):
            self.store.record(p["id"], p.get("availability", "PresenceUnknown"),
                              p.get("activity"), ts, max_gap=self.interval * 2.5)
        return ts

    def run_forever(self):
        self.resolve_users()
        print(f"Polling {len(self.user_ids)} user(s) every {self.interval}s. Ctrl+C to stop.")
        while not self._stop.is_set():
            try:
                self.poll_once()
            except Exception:
                traceback.print_exc()
            self._stop.wait(self.interval)

    def stop(self):
        self._stop.set()
