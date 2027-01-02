"""Every signed NHL deal we can source for the players on this season's rosters, for the rating cards' worth and pay lines.

    python3 nhl/contracts/deals.py --pull [DIR]     download the dataset (or read it from DIR) and rewrite league_deals.csv (never committed: this repo is public and its
                                                    archived pages wait on a rights look; nhl-cards.yml pulls it each night and keeps a locked copy)

Source: github.com/ehlersio/nhl-contracts, public domain (CC0), rebuilt daily from club releases, NHL.com, ESPN and archived CapFriendly pages. Its claims file says which document each number came
from, so this reads the claims and not the merged table, and keeps a pay figure only when the document is about that player:
  - nothing from PuckPedia's posts (house rule), and nothing from PuckPedia, CapWages or Spotrac pages (the dataset reads none);
  - an article counts only when its address names him. The merged table gives Cutter Gauthier $18.0M a year, from a story about a teammate that quoted Leo Carlsson's deal (Dec 31 2026);
  - a deal reported only as "five years, $94 million" counts at its yearly average, which is the cap hit. Not one-year deals:
    their totals can hold bonuses (Claude Giroux in 2025: $2.0M, $4.75M with every bonus);
  - a total that doesn't match years times pay is dropped, and so is an entry-level figure that can only be pay with bonuses in it.
Our own files (contracts.csv, signings.csv) come first where both have a deal. What is still missing stays missing: the card says pay isn't on file.
"""
import argparse, io, json, pathlib, re, sys, time, unicodedata, urllib.error, urllib.request
import pandas as pd

HERE = pathlib.Path(__file__).parent; OUT = HERE / "league_deals.csv"; URL = "https://github.com/ehlersio/nhl-contracts/releases/download/contracts/"
ENTRY_MAX = 1.05                                             # $M: an entry-level cap hit without bonuses is never above this
plain = lambda s: re.sub(r"[^a-z]", "", "".join(c for c in unicodedata.normalize("NFKD", str(s)) if not unicodedata.combining(c)).lower())


def about(row):
    """True when the document is his: an archived contract page, or an article with his last name in its address."""
    if str(row.source_id).startswith("wayback:"): return True
    if str(row.source_id).startswith(("bsky:", "reddit:")) or re.search("puckpedia|capwages|spotrac", str(row.source_url), re.I): return False
    last = plain(str(row.player_name).split(" ", 1)[-1]); return len(last) > 2 and last in plain(str(row.source_url).rsplit("/", 1)[-1])


def clean(c, merged, ids):
    c["claim"] = c.claim_id; m = merged.assign(claim=merged.claim_ids.fillna("").str.split(";")).explode("claim").drop_duplicates("claim").set_index("claim")      # many articles name no season: the merged table places the deal in time
    for k in ("player_id", "start_season", "term_years", "contract_type", "signed_at"): c[k] = c[k].fillna(c.claim.map(m[k]))
    c = c[c.player_id.isin(ids) & c.contract_type.ne("PTO") & c.start_season.notna() & c.term_years.notna()]; c = c.assign(aav=c.cap_hit_usd.fillna(c.aav_usd).fillna((c.total_usd / c.term_years).where(c.term_years > 1)) / 1e6, start=c.start_season.astype(str).str[:4].astype(int), years=c.term_years.astype(int), entry=c.contract_type.eq("ELC") * 1, player_id=c.player_id.astype(int))
    c = c[c.aav.notna() & c.aav.between(.55, 21) & (c.years.between(1, 8))]; c = c[pd.Series([about(r) for r in c.itertuples()], index=c.index, dtype=bool)]
    pay = c.total_usd / 1e6 / c.years; c = c[c.total_usd.isna() | ((pay - c.aav).abs() < .02) | (c.cap_hit_usd.notna() & c.aav_usd.notna())]; c = c[~((c.entry == 1) & (c.aav > ENTRY_MAX))]
    c["rank"] = c.confidence_tier.map(dict(A=0, B=1, C=2, E=3, D=4)); c = c.sort_values(["player_id", "start", "rank", "published_at"])
    n = c.groupby(["player_id", "start"]).aav.agg(lambda v: v.max() - v.min()); split = n[n > .05]; k = c.drop_duplicates(["player_id", "start"]); two = pd.MultiIndex.from_frame(k[["player_id", "start"]]).isin(split.index)   # two documents that disagree: leave it out
    print(len(k), "deals;", int(two.sum()), "left out because sources disagree"); k = k[~two]
    return k.assign(name=k.player_name, signed=k.signed_at, tier=k.confidence_tier, source=k.source_url)[["player_id", "name", "signed", "start", "years", "aav", "entry", "tier", "source"]].round(dict(aav=4)).sort_values(["player_id", "start"])


def book():
    """Every deal on file, ours first: player_id, start, years, aav, source, entry. A later deal ends the one before it."""
    A = pd.concat([pd.read_csv(HERE / f).assign(ours=1) for f in ("contracts.csv", "signings.csv")]); B = pd.read_csv(OUT).assign(ours=0) if OUT.exists() else A.iloc[:0]; d = pd.concat([A, B]); d = d[d.aav.notna()]
    d["entry"] = d.entry.fillna(0) if "entry" in d else 0
    return d.sort_values(["player_id", "start", "ours"], ascending=[True, True, False]).drop_duplicates(["player_id", "start"])


def paid(K, pid, year):
    """The deal he is paid on in the season that starts in that year, or None. K: book()."""
    k = K[(K.player_id == pid) & (K.start <= year) & (year < K.start + K.years)]; return None if not len(k) else k.iloc[-1]


def fetch(name, waits=(20, 60, 120, 240)):
    """One table of the dataset, name.csv, as a frame. Its owner deletes and re-uploads each file at every update and one can stay missing for half an hour (Dec 31 2026), so take the same table's .json when
    the .csv is gone, and try both again before giving up."""
    for w in (*waits, None):
        for f in (name, name.replace(".csv", ".json")):
            try: raw = urllib.request.urlopen(urllib.request.Request(URL + f, headers={"User-Agent": "fineprint-stats/0.1"}), timeout=60).read()
            except (urllib.error.URLError, TimeoutError) as e: why = e; continue
            if f != name: print(f"{name} is missing: read {f}")
            return table(raw if f == name else pd.DataFrame(json.loads(raw)).to_csv(index=False).encode())      # through csv, so blanks and types come out the same either way
        if w is None: sys.exit(f"{name} did not download: {why}")
        print(f"{name}: {why}; trying again in {w} s", flush=True); time.sleep(w)


table = lambda raw: pd.read_csv(io.BytesIO(raw), low_memory=False)


def pull(folder=None):
    get = lambda f: table((pathlib.Path(folder) / f).read_bytes()) if folder else fetch(f)
    ids = set(pd.read_csv(HERE.parent / "game/data/lineups_20262027.csv.gz").player_id); new = clean(get("claims.csv"), get("contracts.csv"), ids); old = len(pd.read_csv(OUT)) if OUT.exists() else 0
    if len(new) < .97 * old: sys.exit(f"only {len(new)} deals against {old} on file: keeping the old file")
    new.to_csv(OUT, index=False); K = book(); have = {p for p in ids if paid(K, p, 2026) is not None}; print(f"{len(new)} deals for {new.player_id.nunique()} players; this season's pay for {len(have)} of {len(ids)} players")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--pull", nargs="?", const="", required=True); pull(a.parse_args().pull or None)
