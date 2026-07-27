# Westport Fishing Report — automated refresh

This folder is a self-contained static site: `index.html` is the report,
`refresh_report.py` regenerates its content weekly using live NOAA tide data
plus a Claude API call (with web search enabled) to refresh the fishing
conditions.

## One-time setup

1. Create a new GitHub repository (public, so GitHub Pages can serve it for
   free) and push these files to its `main` branch.
2. In the repo's **Settings → Secrets and variables → Actions**:
   - Add a **secret** named `ANTHROPIC_API_KEY` with your Anthropic API key
     (get one at https://console.anthropic.com/settings/keys).
   - Add a **variable** named `SITE_URL` set to the GitHub Pages URL this
     repo will have, e.g. `https://<you>.github.io/<repo-name>/`. This just
     fills in the page's Share/Text links — you can leave it unset for now
     and fix it after Pages is live, then re-run the workflow.
3. In the repo's **Settings → Pages**, set the source to "Deploy from a
   branch", branch `main`, folder `/ (root)`. GitHub will give you the
   live URL — that's your `SITE_URL` from step 2.
4. In the **Actions** tab, open "Refresh fishing report" and click
   **Run workflow** once to confirm everything works end to end, then let
   the weekly schedule take over.

## Changing the schedule

Edit the `cron` line in `.github/workflows/refresh-report.yml`
(`0 12 * * 1` = every Monday at 12:00 UTC / ~8am ET). Cron is UTC — adjust
for your timezone and for daylight saving if the exact hour matters.

## What happens on each run

1. `refresh_report.py` fetches live high/low tide predictions from NOAA's
   public CO-OPS API (no key needed) for three stations covering
   Westport, South Norwalk, and Southport (near Penfield Reef).
2. It sends the current `index.html` plus that tide data to `claude-opus-5`
   with the `web_search` tool enabled, asking it to refresh the report's
   content (species, local spots, tide numbers, sources) while leaving the
   page's design and script untouched.
3. It overwrites `index.html` and the workflow commits the change —
   GitHub Pages picks it up automatically within a minute or two.

## Cost

Each run is one Claude API call with web search enabled (a handful of
searches at most). At weekly cadence this runs a few cents a month —
check current pricing at https://platform.claude.com/docs/en/pricing.

## Troubleshooting

- **Workflow fails on the NOAA fetch:** NOAA's API occasionally has brief
  outages; the script logs the error per-station but still asks Claude to
  update everything else. Just re-run the workflow.
- **Report content looks stale or wrong:** the model is instructed not to
  invent tide times, but fishing-report content depends on what its web
  search turns up that day — spot-check the "Sources" section it wrote to
  see what it actually used.
- **Share links point to the wrong URL:** set/update the `SITE_URL`
  repository variable and re-run the workflow — the script substitutes it
  in on every run.
