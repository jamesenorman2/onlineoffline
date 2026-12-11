# Teams presence tracker

Records Microsoft Teams presence (Available / Busy / Away / Offline) for a list of
people and charts it: a daily timeline, hours in each status, and an hour-of-day
heatmap of when people are online.

It reads presence through the **Microsoft Graph presence API**, the same data the
Teams web client shows, rather than scraping the Teams web page. Scraping
`teams.microsoft.com` breaks whenever Microsoft changes the page and goes against
the Microsoft 365 terms. Graph is the supported route.

Graph only returns *current* presence, with no history, so this app polls it on
an interval (60 s by default) and stores the results in SQLite.

![Dashboard (simulated data)](docs/screenshot.png)

No third-party packages: Python 3.9+ standard library only.

## Try it with simulated data

```bash
python app.py demo
```

Open http://127.0.0.1:8000. The page shows a "Simulated data" banner.

## Use it with real Teams data

### 1. Register an app in Microsoft Entra ID

Entra admin center → App registrations → New registration.

**Delegated mode (sign in as yourself, simplest):**
- Authentication → *Allow public client flows* = **Yes** (needed for device-code sign-in).
- API permissions → Microsoft Graph → *Delegated*: `Presence.Read.All`, `User.ReadBasic.All`.
- If your tenant blocks user consent, an admin must click *Grant admin consent*.

**Application mode (runs unattended, no sign-in):**
- Certificates & secrets → new client secret.
- API permissions → Microsoft Graph → *Application*: `Presence.Read.All`, `User.Read.All`.
- Needs *Grant admin consent* from a tenant admin.

### 2. Configure

```bash
cp config.example.json config.json
```

Fill in `tenant_id`, `client_id`, the `users` to track (their email/UPN), and
`client_secret` only if you use application mode.

### 3. Sign in (delegated mode only)

```bash
python app.py login
```

Follow the printed instructions (go to microsoft.com/devicelogin and enter the code).
A refresh token is cached in `.token_cache.json` (git-ignored).

### 4. Run

```bash
python app.py run
```

This collects and serves the dashboard together. Use `collect` and `serve` to run
them separately, for example collecting on an always-on machine.

The collector only records while it is running, so leave it running on a machine
that stays on. Times when it wasn't running appear as gaps and aren't counted.

## How the status mapping works

| Chart state | Graph `availability` values |
|---|---|
| Available | Available |
| Busy | Busy, DoNotDisturb |
| Away | Away, BeRightBack, AvailableIdle, BusyIdle |
| Offline | Offline, PresenceUnknown, OffWork |

"Online" in the totals means Available + Busy.

## Before tracking colleagues

Presence is personal data. In the UK/EU, systematically logging when named
employees are online is workplace monitoring under UK GDPR. It normally needs a
lawful basis, telling the people being tracked, and often a DPIA. Check with HR,
IT and your data-protection officer before running this on anyone but yourself.
Presence is also a weak measure of work: people show "Away" while working
outside Teams, and "Available" while away from their desk.

## Layout

```
app.py               CLI: login | collect | serve | run | demo
presence/auth.py     Entra ID device-code / client-credentials tokens
presence/graph.py    Graph calls: user lookup, getPresencesByUserId (650 ids/call)
presence/collector.py polling loop
presence/store.py    SQLite, presence stored as intervals
presence/server.py   JSON API + static files
presence/demo.py     simulated data generator
web/index.html       dashboard (vanilla JS + SVG, light/dark)
```
