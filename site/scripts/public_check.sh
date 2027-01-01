#!/usr/bin/env bash
# What a stranger gets from the site: public pages open, private ones don't, and the pages.dev address still asks for sign-in.
W=https://www.fineprintsports.com; P=https://fineprintsports.pages.dev; bad=0
get() { curl -sS -m 20 -o /tmp/body -w '%{http_code} %{redirect_url}' "$1" 2>/tmp/err || echo "none $(tr '\n' ' ' </tmp/err)"; }
want() {   # label, address, pattern the answer must match
  local r; r=$(get "$2"); r=$(sed -E "s#//[a-z0-9-]+\.cloudflareaccess#//team.cloudflareaccess#" <<<"$r"); if [[ "$r" =~ $3 ]]; then echo "ok    $1: ${r%%\?*}"; else echo "WRONG $1: ${r%%\?*} (wanted $3)"; bad=1; fi
}
echo "DNS www:  $(dig +short www.fineprintsports.com | tr '\n' ' ')"; echo "DNS bare: $(dig +short fineprintsports.com | tr '\n' ' ')"; echo "DNS mail: $(dig +short MX fineprintsports.com | tr '\n' ' ')"
for u in / /nhl/ /nfl/ /nba/ /nhl/playoffs/ /nhl/models/ /privacy/; do want "public $u" "$W$u" '^200'; done
get "$W/" >/dev/null; grep -q "The Fine Print" /tmp/body && echo "ok    the home page is ours" || { echo "WRONG the home page isn't ours"; bad=1; }
want "bare address forwards" "https://fineprintsports.com/" '^30[18] https://www\.fineprintsports\.com/'
want "beta locked" "$W/beta/" '^(401|403|404) '
want "player cards locked" "$W/beta/nhl/cards/" '^(401|403|404) '
want "live relay locked" "$W/api/live/scores" '^(401|403|404) '
want "pages.dev asks for sign-in" "$P/" '^302 https://[a-z0-9-]+\.cloudflareaccess\.com/'
exit $bad
