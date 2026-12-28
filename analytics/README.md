# Gameplay analytics

Sharing is optional and off by default. Choose Allow on the main menu to participate. Change your choice there at any time. Declining clears the local analytics ID and unsent reports. Previous submissions expire separately. The game respects the Global Privacy Control signal.

After you start or load a career, BRFut sends a random profile identifier, a random session identifier, session start time, platform, active seconds, starting club codes and totals for completed live matches, quick simulations and season rollovers. The endpoint is hosted by Cloudflare, which processes network information such as IP addresses to route and rate-limit traffic and derive a country code. The application database stores the country code and does not store IP addresses, manager names, save names, game files or chat content. A scheduled cleanup removes records older than 90 days each day. Offline reports are retried on reconnect or next launch for up to seven days. Changing devices or clearing local storage can produce another identifier.

A session begins when entering a career and restarts after reopening the game or after 30 minutes of inactivity. Time in a hidden window and idle periods beyond five minutes are excluded. Counts are approximate. A closed window may lose the last minute. Matches count when a live result is recorded or a quick simulation succeeds. Background fixtures and delegated calendar simulations are excluded. Completing a season means successfully rolling into the next year. Club popularity measures career starts. Country popularity measures distinct participating profiles per connection country. An unknown club uses code zero. Preserve existing club numbers when extending the club list.

## Operator report

Only the Cloudflare account operator can query the D1 database. Run `python3 analytics/report.py --days 30` with an authenticated Wrangler CLI and open the resulting local HTML file. Set the WRANGLER environment variable if the executable is outside PATH. The time range is 1–90 days. The report contains aggregate counts only. Do not publish the output. There is no public query endpoint.

Public client submissions are validated, rate limited and deduplicated by session and revision. They can still be fabricated. Do not use them as proof of identity, revenue or exact audience size.
