# 🎄 Ugly Sweater Deadline Agent 🧶

A deliberately tacky personal agent that **lives on a Fly.io Sprite**, built
during **Fly.io Hack-mas 2026** (Dec 26, 2026 – Jan 1, 2027). It ranks my
bounty deadlines by **prize-per-hour** (urgency-boosted inside 48h), weaves in
my assigned GitHub issues, files a daily briefing issue back through the
connector when the top priority changes or bedtime hits (autonomous loop,
once a day), plays a jingle, and refuses new work past my
**20:00 WIB bedtime cutoff** — the sweater says SLEEP.

## The Sprites connector (the Hack-mas requirement)

The agent reads GitHub through a **Sprites connector**; the OAuth credential
stays in the Fly organization and **never enters the Sprite**:

1. Inside the Sprite it discovers the connector:
   `sprite-env connectors find github --json`
2. If `match: "connected"`, it calls `connector.gateway_base_url + /issues?...`
   with **no `Authorization` header** — the Sprites gateway identifies the
   Sprite, checks the access policy, and attaches the stored credential.
3. If the connector isn't connected yet, the UI shows the exact `next_step`
   instead of failing silently, and the local deadline engine keeps working.
   No fake data, ever.

This codebase contains no API key and never reads one from the environment
(`GITHUB_GATEWAY_URL` is a URL-only override for local gateway testing).

## Run it on a Sprite

Prereqs: Fly.io account (Free plan welcome credit is enough — no card),
`flyctl` installed and `fly auth login` done.

1. Dashboard: organization → **Connectors → Add connection → GitHub**, approve
   OAuth, grant access to Sprites with name prefix `ugly-sweater`, Save.
2. Deploy:
   ```
   ./scripts/deploy-sprite.sh <your-org-slug> ugly-sweater
   ```
   The script creates the Sprite, copies `app.py` in, verifies the connector
   from inside, registers an `http` service on port 8080, makes the URL
   public, and prints the demo URL.
3. Open the demo URL, hit **🔔 JINGLE MY PRIORITIES**, knit a deadline.

## Run it locally

```
python3 app.py            # http://localhost:8080
python3 -m unittest discover tests
```

Python 3 standard library only — zero dependencies, instant boot, tiny
footprint on the Sprite. Tasks persist to `tasks.json` next to `app.py`;
`CUTOFF_HOUR`, `PORT`, and `GITHUB_REPO=owner/repo` (briefing-issue target)
are configurable. Past the cutoff, adding tasks is blocked server-side (409).

MIT. Tacky on purpose, useful by accident.
