"""Minimal Microsoft Graph client for user lookup and presence."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

GRAPH = "https://graph.microsoft.com/v1.0"
BATCH_LIMIT = 650  # max ids per getPresencesByUserId call


class GraphClient:
    def __init__(self, token_provider):
        self.tokens = token_provider

    def _call(self, method, path, body=None, retries=3):
        data = json.dumps(body).encode() if body is not None else None
        for attempt in range(retries + 1):
            req = urllib.request.Request(GRAPH + path, data=data, method=method)
            req.add_header("Authorization", "Bearer " + self.tokens.get_token())
            req.add_header("Content-Type", "application/json")
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    return json.loads(resp.read() or b"{}")
            except urllib.error.HTTPError as e:
                if e.code in (429, 503, 504) and attempt < retries:
                    time.sleep(int(e.headers.get("Retry-After", 5 * (attempt + 1))))
                    continue
                detail = e.read().decode(errors="replace")[:500]
                raise RuntimeError(f"Graph {method} {path} -> HTTP {e.code}: {detail}") from None

    def get_user(self, upn_or_id):
        q = urllib.parse.quote(upn_or_id)
        return self._call("GET", f"/users/{q}?$select=id,displayName,userPrincipalName,mail")

    def presences(self, user_ids):
        out = []
        for i in range(0, len(user_ids), BATCH_LIMIT):
            chunk = user_ids[i:i + BATCH_LIMIT]
            res = self._call("POST", "/communications/getPresencesByUserId", {"ids": chunk})
            out.extend(res.get("value", []))
        return out
