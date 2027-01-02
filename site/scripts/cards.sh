#!/usr/bin/env bash
# The nightly rating cards and the hosted app, under /beta/ of a finished site build. Used by nhl-cards.yml and site-live.yml.
#   cards.sh lock IN_DIR FILE.enc          locks a folder (nhl/cards/data, app) into one encrypted file: workflow artifacts of a public repo are public
#   cards.sh put FILE.enc DIST             opens it into DIST/beta/
#   cards.sh latest FILE.enc               downloads the last good one (needs GH_TOKEN)
#   cards.sh pay FILE.enc CSV              takes the last good pay file out of it
#   cards.sh site DIR                      finds the site build that is live now: its files to DIR/dist, its commit to DIR/sha
#   cards.sh visit                         opens the cards, their data and the app with no sign-in, and fails unless every address is shut.
#                                          SITE_OPEN=on (a repo variable) once the public address is open: then it has to answer
# The key comes from the Cloudflare token both workflows already have (CF_TOKEN), so there is no new secret.
set -euo pipefail
REPO="${GITHUB_REPOSITORY:-Eric-DuBose/fineprintsports}"; NAME=nhl-cards-locked
key() { [ -n "${CF_TOKEN:-}" ] || { echo "no CF_TOKEN" >&2; exit 1; }; CARDS_KEY=$(printf 'nhl-cards:%s' "$CF_TOKEN" | sha256sum | cut -d' ' -f1); export CARDS_KEY; }
crypt() { openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -pass env:CARDS_KEY "$@"; }

case "$1" in
  lock) key; tar -C "$2" -czf - . | crypt -salt -out "$3"; echo "locked: $(stat -c %s "$3") bytes" ;;
  put)
    key; new=$(mktemp -d); crypt -d -in "$2" | tar -C "$new" -xzf -
    n=$(find "$new/nhl/cards/data/p" -name '*.json' | wc -l); [ "$n" -ge 600 ] && [ -f "$new/nhl/cards/data/index.json" ] && [ -f "$new/app/index.html" ] || { echo "the locked file is not whole: $n cards" >&2; exit 1; }
    mkdir -p "$3/beta/nhl/cards"; rm -rf "$3/beta/nhl/cards/data" "$3/beta/app"; cp -r "$new/nhl/cards/data" "$3/beta/nhl/cards/data"; cp -r "$new/app" "$3/beta/app"; rm -rf "$new"; echo "in place: $n cards and the app" ;;
  pay) key; t=$(mktemp -d); crypt -d -in "$2" | tar -C "$t" -xzf - ./pay/league_deals.csv; mv "$t/pay/league_deals.csv" "$3"; rm -rf "$t" ;;
  latest)
    id=$(gh api "repos/$REPO/actions/artifacts?name=$NAME&per_page=20" --jq '[.artifacts[]|select(.expired|not)|select(.workflow_run.head_branch=="main")]|sort_by(.created_at)|last|.id // empty')
    [ -n "$id" ] || { echo "no saved cards yet" >&2; exit 1; }
    t=$(mktemp -d); gh api "repos/$REPO/actions/artifacts/$id/zip" > "$t/a.zip"; unzip -q "$t/a.zip" -d "$t"; mv "$t/cards.enc" "$2"; rm -rf "$t" ;;
  site)
    # a green run may have built without deploying, so the deploy step itself is read
    for id in $(gh api "repos/$REPO/actions/workflows/site-live.yml/runs?branch=main&status=completed&per_page=15" --jq '.workflow_runs[].id'); do
      ok=$(gh api "repos/$REPO/actions/runs/$id/jobs" --jq '[.jobs[].steps[]?|select(.name=="Deploy to Cloudflare Pages" and .conclusion=="success")]|length'); [ "$ok" -gt 0 ] || continue
      art=$(gh api "repos/$REPO/actions/runs/$id/artifacts" --jq '[.artifacts[]|select(.name=="site-dist" and (.expired|not))][0].id // empty'); [ -n "$art" ] || { echo "the live site's build (run $id) is no longer kept: run the website daily build first" >&2; exit 1; }
      mkdir -p "$2/dist"; gh api "repos/$REPO/actions/runs/$id" --jq .head_sha > "$2/sha"; gh api "repos/$REPO/actions/artifacts/$art/zip" > "$2/a.zip"; unzip -q "$2/a.zip" -d "$2/dist"; rm "$2/a.zip"; echo "live site: run $id, commit $(cat "$2/sha")"; exit 0
    done
    echo "no deployed website build in the last 15 runs: run the website daily build first" >&2; exit 1 ;;
  visit)
    bad=0; code() { curl -s -o /dev/null -m 20 -w '%{http_code}' "$1" || true; }
    open=$(code https://www.fineprintsports.com/)
    if [ "${SITE_OPEN:-}" = on ] && [ "$open" != 200 ]; then echo "::error::www.fineprintsports.com answered $open, so nobody checked that /beta/ is shut there. Open www.fineprintsports.com/beta/nhl/cards/ in a private window: anything but \"Not found\" means take the public address down first"; bad=1; fi
    for p in nhl/cards/ nhl/cards/data/index.json nhl/cards/data/p/8476453.json app/ app/app.js; do
      c=$(code "https://fineprintsports.pages.dev/beta/$p"); [[ "$c" =~ ^(302|401|403|404)$ ]] || { echo "::error::pages.dev/beta/$p answered $c with no sign-in"; bad=1; }
      if [ "$open" = 200 ]; then c=$(code "https://www.fineprintsports.com/beta/$p"); [ "$c" = 404 ] || { echo "::error::www/beta/$p answered $c with no sign-in. It is live now: take the public address down first (Cloudflare, the project's custom domains), then look into it"; bad=1; }; fi
    done
    [ "$open" = 200 ] || [ "${SITE_OPEN:-}" = on ] || echo "the public address is not open yet ($open), so only pages.dev was checked"
    [ $bad = 0 ] && echo "shut to visitors"; exit $bad ;;
  *) echo "usage: see the top of this file" >&2; exit 2 ;;
esac
