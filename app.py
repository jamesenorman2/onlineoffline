#!/usr/bin/env python3
"""Teams presence tracker.

  python app.py login      sign in (device code) - delegated mode only
  python app.py collect    poll presence and store it
  python app.py serve      run the dashboard
  python app.py run        collect + serve together
  python app.py demo       build demo.db with simulated data and serve it
"""
import argparse
import json
import os
import sys
import threading

from presence.store import Store


def load_config(path):
    if not os.path.exists(path):
        sys.exit(f"{path} not found. Copy config.example.json to config.json and fill it in.")
    with open(path) as f:
        return json.load(f)


def main():
    p = argparse.ArgumentParser(description="Teams presence tracker")
    p.add_argument("command", choices=["login", "collect", "serve", "run", "demo"])
    p.add_argument("--config", default="config.json")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    a = p.parse_args()

    from presence.server import serve

    if a.command == "demo":
        if os.path.exists("demo.db"):
            os.remove("demo.db")
        from presence.demo import generate
        store = Store("demo.db")
        print("Generating simulated data...")
        generate(store)
        return serve(store, a.host, a.port)

    cfg = load_config(a.config)
    store = Store(cfg.get("database", "presence.db"))
    if a.command == "serve":
        return serve(store, a.host, a.port)

    from presence.auth import TokenProvider
    from presence.collector import Collector
    tokens = TokenProvider(cfg)
    if a.command == "login":
        tokens.device_login()
        return
    collector = Collector(cfg, store, tokens)
    if a.command == "collect":
        try:
            collector.run_forever()
        except KeyboardInterrupt:
            pass
        return
    threading.Thread(target=collector.run_forever, daemon=True).start()
    serve(store, a.host, a.port)


if __name__ == "__main__":
    main()
