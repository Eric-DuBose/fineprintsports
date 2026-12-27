"""What teams pay goalies for: how much they play, how well, how long they have done it, and what they were paid last time.

`python3 nhl/contracts/goalies.py --pull DIR` rebuilds goalie_deals.csv from DIR/contracts.csv, the file on the `contracts` release of
github.com/ehlersio/nhl-contracts (public domain, CC0; club releases, NHL.com, ESPN and archived CapFriendly pages; nothing from puckpedia.com, capwages.com or spotrac.com).
goalie_deals.csv holds every goalie deal with its pay that signings.csv and contracts.csv lack. entry = 1 for entry-level deals, which count as "no market pay yet".
Paper: docs/whitepapers/nhl-resign-cost.md, "Goalies (v3)".
"""
import argparse, functools, pathlib
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).parent
CAPS = {2003: 39.0, 2004: 39.0, 2005: 39.0, 2006: 44.0, 2007: 50.3, 2008: 56.7, 2009: 56.8, 2010: 59.4, 2011: 64.3, 2012: 60.0, 2013: 64.3, 2014: 69.0, 2015: 71.4}   # ceilings before resign.PAST picks up; $M
FULL = {2012: 48, 2019: 70, 2020: 56}          # games a team played in short seasons
HALF = 1.                                     # years for a season to lose half its weight
MIX = 1500                                     # shots of league-average goaltending mixed in (about a full season's worth)
FEW = 10        # recent starts below which a goalie is priced at what such goalies usually get (typical)
PLAY = ["work", "saves", "past", "entry", "unknown", "career", "top"]   # what the price reads, plus age and free agency


@functools.lru_cache(1)
def seasons():
    s = pd.read_csv(HERE / "seasons.csv.gz"); s = s[s.G == "G"].assign(starts=lambda d: d.starts.fillna(0), sv_pct=lambda d: d.sv_pct.fillna(.9))
    return s, s.groupby("season")[["sv_pct", "gp"]].apply(lambda d: np.average(d.sv_pct, weights=d.gp)), pd.to_datetime(s.groupby("player_id").born.first())


@functools.lru_cache(1)
def nights():
    """Every goalie game since 2021-22, with the league's save rate that season."""
    import resign
    d = resign.games()[0]; d = d[d.pos == "G"]; d = d.assign(season=np.where(d.day.dt.month >= 9, d.day.dt.year, d.day.dt.year - 1)); t = d.groupby("season")[["goals_against", "shots_against"]].sum()
    return d, 1 - t.goals_against / t.shots_against


@functools.lru_cache(None)
def played(season, on):
    """How many games a team had played that season by a date."""
    d, _ = nights(); return max(d[(d.season == season) & (d.day < pd.Timestamp(on))].starter.sum() / 32, 1)


def record(pid, on):
    """His seasons before a date: how many years ago, share of the schedule played, starts, saves above a league-average goalie, shots."""
    s, lg, _ = seasons(); d, now = nights(); t = pd.Timestamp(on); cur = t.year if t.month >= 9 else t.year - 1; out = []
    for x in s[(s.player_id == pid) & (s.season < 2021) & ((s.season < cur) | ((s.season == cur) & (5 <= t.month < 9)))].itertuples():
        g = FULL.get(x.season, 82); out.append((cur - x.season, 1., x.starts, x.starts / g, x.gp * 28 * (x.sv_pct - lg[x.season]), x.gp * 28))
    for y, x in d[(d.player_id == pid) & (d.day < t)].groupby("season"):
        g = 84 if y >= 2026 else 82; out.append((cur - y, min(played(y, on) / g, 1.), x.starter.sum(), x.starter.sum() / g, (x.shots_against - x.goals_against).sum() - x.shots_against.sum() * now[y], x.shots_against.sum()))
    return pd.DataFrame(out, columns=["ago", "part", "starts", "share", "saves", "shots"]).astype(float)


@functools.lru_cache(1)
def deals():
    """Every goalie deal on file: goalie_deals.csv, signings.csv and contracts.csv."""
    import resign
    a = pd.read_csv(HERE / "goalie_deals.csv"); b = pd.read_csv(HERE / "signings.csv").query("pos == 'G'"); c = pd.read_csv(HERE / "contracts.csv"); c = c[c.player_id.isin(set(seasons()[0].player_id)) & c.aav.notna()]
    d = pd.concat([b.assign(entry=0, ours=True), c.assign(entry=0, ours=False), a.assign(ours=False)], ignore_index=True).drop_duplicates(["player_id", "start"]); day = pd.to_datetime(d.signed); same = [((d.player_id == p) & (d.years == y) & ((day - t).abs().dt.days <= 5) & (np.arange(len(d)) < i)).any() for i, (p, y, t) in enumerate(zip(d.player_id, d.years, day))]; d = d[~np.array(same)]   # one contract filed under two start years: ours is checked, so it stays
    cap = CAPS | resign.PAST | resign.NOW
    return d.assign(share=d.aav / d.start.map(cap)).sort_values("signed")[["player_id", "name", "signed", "start", "years", "aav", "entry", "ours", "summer", "share"]]


def ability(pid, on, start, wait=0.):
    """The numbers his price is read from on a date, for a deal starting July 1 of `start`. wait: years to age him first (later.py)."""
    import later
    h = record(pid, on); w = .5 ** (h.ago / HALF); _, _, born = seasons(); t = pd.Timestamp(on); age = (pd.Timestamp(start, 7, 1) - born[pid]).days / 365.25
    cur = h.part[h.ago == 0].iloc[0] if (h.ago == 0).any() else min(played(t.year if t.month >= 9 else t.year - 1, on) / 82, 1.) if t >= pd.Timestamp(2021, 9, 1) else 0. if t.month >= 9 or t.month < 5 else 1.
    full = cur + sum(.5 ** (i / HALF) for i in range(1, 5)); s = seasons()[0]; s = s[(s.player_id == pid) & (s.season < start) & (s.season <= t.year)]
    f = dict(work=(w * h.share).sum() / full, saves=1000 * (w * h.saves).sum() / ((w * h.shots).sum() + MIX), top=h.share[h.ago <= 3].nlargest(2).sum() / 2, starts=h.starts.sum(), recent=h.starts[h.ago <= 2].sum())
    if wait > 0: f["work"] = max(f["work"] + later.change(f["work"], 0., age - wait, wait, part="starts"), 0); f["saves"] += 1000 * later.change(f["saves"] / 1000, 0., age - wait, wait, part="sv"); f["starts"] += 82 * f["work"] * wait
    q = deals(); q = q[(q.player_id == pid) & (q.start < start) & (q.signed < str(on))]; last = q.sort_values("start").iloc[-1] if len(q) else None; none = last is None; new = not none and bool(last.entry)
    return f | dict(career=f["starts"] ** .5, entry=float(new), unknown=float(none), past=0. if new or none else last.share ** .5, ufa=float(age >= 27 or (s.gp >= 30).sum() >= 7), a27=max(age - 27, 0.), a32=max(age - 32, 0.))


def inputs(S, wait=None): return pd.DataFrame([ability(r.player_id, r.signed, r.start, 0. if wait is None else wait[r.Index]) for r in S.itertuples()], S.index)


@functools.lru_cache(2)
def history(few=False):
    """The deals prices are learned from: not entry-level, since 2010, by goalies with 10 or more NHL starts in the three seasons before. Older summers hold only goalies still around in July 2024.
    few: the deals of goalies with fewer starts than that instead."""
    import resign
    d = deals(); d = d[(d.entry == 0) & (d.start >= 2010)]; day = pd.to_datetime(d.signed); d = d.assign(summer=d.summer.fillna(day.dt.year - (day.dt.month < 3)).astype(int), pos="G", group="G"); d = d[[len(record(r.player_id, r.signed)) > 0 for r in d.itertuples()]]; f = inputs(d); d = d.drop(columns="entry").join(f); d = d[d.recent < FEW] if few else d[(d.recent >= FEW) | d.ours]
    def path(s): return resign.KNOWN[s] if s in resign.KNOWN else {y: resign.PAST[y] for y in range(s, 2024)} if s in (2020, 2021) else {s: (CAPS | resign.PAST)[s]}   # the flat cap of 2020 to 2023 was announced; before that, one season at a time
    return d.assign(ahead=[resign.ahead(r.start, path(r.summer)) for r in d.itertuples()], cap=[resign.ceiling(r.start, path(r.summer)) for r in d.itertuples()])


def typical(pid, on):
    """(share of the cap, years) usually paid to a goalie with too few NHL starts for the model to read: the median of such deals signed before."""
    d = history(True); d = d[(d.signed < str(on)) & (d.player_id != pid)]; return float((d.aav / d.ahead).median()), float(d.years.median())


def pull(folder):
    c = pd.read_csv(pathlib.Path(folder) / "contracts.csv", low_memory=False); s, _, _ = seasons()
    c = c[c.player_id.isin(set(s.player_id)) & c.contract_type.ne("PTO") & c.start_season.notna() & c.signed_at.notna() & c.term_years.notna()]; c = c.assign(aav=(c.cap_hit_usd.fillna(c.aav_usd) / 1e6).round(4), start=c.start_season.str[:4].astype(int), player_id=c.player_id.astype(int), entry=c.contract_type.eq("ELC") * 1, years=c.term_years.astype(int))
    have = {(a, b) for f in ("signings", "contracts") for a, b in pd.read_csv(HERE / f"{f}.csv")[["player_id", "start"]].itertuples(index=False)}
    c = c[c.aav.notna() & np.array([(a, b) not in have for a, b in zip(c.player_id, c.start)])].rename(columns=dict(player_name="name", signed_at="signed", best_tier="tier")).sort_values(["signed", "player_id"]).drop_duplicates(["player_id", "start"], keep="last")
    c[["player_id", "name", "signed", "start", "years", "aav", "entry", "tier"]].to_csv(HERE / "goalie_deals.csv", index=False); print(len(c), "deals,", c.player_id.nunique(), "goalies")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--pull", required=True); pull(a.parse_args().pull)
