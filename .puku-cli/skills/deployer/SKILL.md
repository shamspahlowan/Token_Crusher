---
name: deployer
description: Use this once the integrated service runs locally, for ANY domain, to get it onto a public HTTPS endpoint verified reachable from outside the local network, with a Docker fallback ready as insurance. Re-run the deploy-and-verify steps after every meaningful change, and once more as the very last action before the deadline.
---

# Deployer

## Why this exists (rubric mapping)
Deployment & Reproducibility (5 pts) and most of Performance &
Reliability (10 pts) live here, plus part of Documentation (5 pts):
a correct service that judges can't reach or that times out scores
worse than a simpler one that's rock solid and reachable.

## Platform choice for a 4-hour judging window (checked live, mid-2026)
This isn't a "any platform is fine" situation, the platforms behave
differently in exactly the way that matters tonight:

- **Render free tier**: permanently free, but spins down after 15 min
  of inactivity with a 30-60s cold start on the next request. Fine if
  you set up a keep-alive ping; risky if you forget and the judge's
  first hit lands cold.
- **Railway**: no permanent free tier anymore, but new accounts get a
  one-time $5 trial credit (30 days) with no sleep/cold-start behavior
  at all, full uptime. A small FastAPI service burns roughly
  $0.30-0.50/month in compute, so the $5 trial comfortably covers a
  single night of heavy judging traffic with zero cold-start risk.
  **This makes Railway's trial the better choice specifically for a
  short judging window**, even though it's not viable long-term.
- **Fly.io free tier**: 3 shared VMs, can scale to zero but wakes in
  under a second, much gentler than Render's 30-60s if it does sleep.

**Recommendation for tonight**: deploy to Railway's trial first for
zero cold-start risk during judging. Keep Render or Fly as a backup
deploy target, and keep the Docker fallback buildable regardless of
which platform you pick, in case anything goes sideways.

## Instructions

1. Confirm the service binds to `0.0.0.0` and reads its port from an
   env var, never hardcoded.
2. Confirm zero secrets anywhere in the repo, commit history, README,
   or screenshots. Real values live only in the hosting platform's
   env var settings, or the submission form's private field.
   `.env.example` gets names only.
3. Push to whichever platform you connected during pre-event setup.
   If a working deploy pipeline wasn't already verified before the
   round started, do that dummy deploy now, before anything else.
4. Verify from OUTSIDE the local machine/network (phone hotspot, a
   different device, or an online HTTP client), not just localhost:
   - `GET /health` responds within a few seconds.
   - The main endpoint, called with a sample request, returns a valid
     response.
5. **If using Render's free tier (or anything else that sleeps)**: set
   up a keep-alive ping for the judging window. Either an external
   pinger (UptimeRobot, free, ping every 5-14 minutes) or the GitHub
   Actions cron workflow in `references/keepalive_workflow.yml`
   (pings `/health` every 14 minutes, comfortably under the 15-minute
   sleep threshold). Railway's trial doesn't need this.
6. In parallel, keep the Docker fallback buildable:
   `docker build -t hackathon-team .`
   `docker run -p 8000:8000 --env-file judging.env hackathon-team`
   Confirm it starts and `/health` responds within 60 seconds. This is
   the insurance policy if the live URL becomes unreachable.
7. Use `references/Dockerfile.template` and `references/.dockerignore_template`
   (rename by stripping `_template` when copying in) to keep the image
   lean: no GPU, no large model weights, no `.git`/`venv` baked in.
8. Document the exact run command, port, and required env var NAMES
   (not values) in the README. This is the Documentation rubric points
   that are easy to lose by forgetting, not by getting wrong.

## Final pre-submission pass
Re-run step 4 one more time right before submitting. Deploys can
silently break between when you last checked and the deadline, and a
judge hitting a dead URL costs far more than the two minutes this
re-check takes.
