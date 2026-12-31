#!/usr/bin/env bash
# Finds Cloudflare Access's team address and application id for the private site, from the login redirect a stranger gets.
# The X sign-in page needs both to check who is visiting. Fails when the lock is off, so the page is never set up without it.
# With --save it writes them to GITHUB_OUTPUT. Neither is a password, but both are masked in the log.
set -euo pipefail
to=$(curl -sS -o /dev/null -w '%{redirect_url}' https://fineprintsports.pages.dev/signin/x)
team=$(sed -nE 's#^https://([a-z0-9-]+\.cloudflareaccess\.com)/.*#\1#p' <<< "$to")
aud=$(sed -nE 's#.*[?&]kid=([0-9a-f]{64}).*#\1#p' <<< "$to")
[ -n "$team" ] && [ -n "$aud" ] || { echo "::error::the private site did not send a stranger to the Access login"; exit 1; }
echo "::add-mask::$team"; echo "::add-mask::$aud"
if [ "${1:-}" = --save ]; then printf 'team=%s\naud=%s\n' "$team" "$aud" >> "$GITHUB_OUTPUT"; fi
echo "The private site is locked: a stranger is sent to the Access login."
