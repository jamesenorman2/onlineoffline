"""Microsoft Entra ID (Azure AD) sign-in for Microsoft Graph, standard library only.

Two modes:
  * Delegated (default): device-code sign-in as yourself. Needs the delegated
    permissions Presence.Read.All and User.ReadBasic.All. A refresh token is
    cached in .token_cache.json so you only sign in once.
  * Application: set "client_secret" in config.json. Needs the *application*
    permissions Presence.Read.All and User.Read.All with admin consent.
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

DELEGATED_SCOPES = "offline_access https://graph.microsoft.com/Presence.Read.All https://graph.microsoft.com/User.ReadBasic.All"
APP_SCOPE = "https://graph.microsoft.com/.default"
CACHE_FILE = ".token_cache.json"


class AuthError(RuntimeError):
    pass


def _post(url, data):
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=body, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        payload = json.loads(e.read() or b"{}")
        return payload  # caller inspects "error"


class TokenProvider:
    def __init__(self, config, cache_path=CACHE_FILE):
        self.tenant = config["tenant_id"]
        self.client_id = config["client_id"]
        self.client_secret = config.get("client_secret") or ""
        self.cache_path = cache_path
        self._token = None
        self._expires = 0
        self._refresh = None
        self._load_cache()

    @property
    def _base(self):
        return f"https://login.microsoftonline.com/{self.tenant}/oauth2/v2.0"

    def _load_cache(self):
        if os.path.exists(self.cache_path):
            with open(self.cache_path) as f:
                self._refresh = json.load(f).get("refresh_token")

    def _save(self, result):
        if "access_token" not in result:
            raise AuthError(f"{result.get('error')}: {result.get('error_description')}")
        self._token = result["access_token"]
        self._expires = time.time() + int(result.get("expires_in", 3600)) - 120
        if result.get("refresh_token"):
            self._refresh = result["refresh_token"]
            with open(self.cache_path, "w") as f:
                json.dump({"refresh_token": self._refresh}, f)
            os.chmod(self.cache_path, 0o600)

    def device_login(self):
        """Interactive sign-in: prints a code to enter at microsoft.com/devicelogin."""
        if self.client_secret:
            print("client_secret is set, so application mode is used: no sign-in needed.")
            return self.get_token()
        flow = _post(f"{self._base}/devicecode", {"client_id": self.client_id, "scope": DELEGATED_SCOPES})
        if "device_code" not in flow:
            raise AuthError(f"{flow.get('error')}: {flow.get('error_description')}")
        print(flow["message"])
        interval = int(flow.get("interval", 5))
        deadline = time.time() + int(flow.get("expires_in", 900))
        while time.time() < deadline:
            time.sleep(interval)
            result = _post(f"{self._base}/token", {
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                "client_id": self.client_id,
                "device_code": flow["device_code"],
            })
            err = result.get("error")
            if err == "authorization_pending":
                continue
            if err == "slow_down":
                interval += 5
                continue
            self._save(result)
            print("Signed in.")
            return self._token
        raise AuthError("Device code expired before sign-in completed.")

    def get_token(self):
        if self._token and time.time() < self._expires:
            return self._token
        if self.client_secret:
            self._save(_post(f"{self._base}/token", {
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "scope": APP_SCOPE,
            }))
        elif self._refresh:
            self._save(_post(f"{self._base}/token", {
                "grant_type": "refresh_token",
                "client_id": self.client_id,
                "refresh_token": self._refresh,
                "scope": DELEGATED_SCOPES,
            }))
        else:
            raise AuthError("Not signed in. Run: python app.py login")
        return self._token
