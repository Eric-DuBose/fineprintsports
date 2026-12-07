"""The Fine Print's NBA house models.

xW   Pythagorean expected wins: PF^14 / (PF^14 + PA^14) x games played (Morey's NBA exponent, ~13.9).
     Descriptive: what a team's scoring margin says its record "should" be so far.
     ±xW = actual wins minus xW. Positive: winning more close games than the margin supports.

FPR  Fine Print Rating: per-game point differential shrunk toward 0 by games played,
     FPR = DIFF x GP / (GP + K). Early-season margins are noisy; K games of "average" are blended in.
     K = 12 for now (a starting value; calibrate on past seasons' first-half vs second-half margins).

PROJ Projected final wins: W + games left x (0.5 + 0.033 x FPR). One point of margin ~ 2.7 wins over 82.

Game win probability (tonight preview): expected home margin = FPR_home - FPR_away + HCA (2.5 points),
     P(home win) = Phi(margin / 12.5), 12.5 being roughly the spread of NBA game margins around the expectation.
"""
import math

SEASON_GAMES = 82
PYTHAG_EXP = 14
K_SHRINK = 12
WINS_PER_POINT = 0.033
HCA = 2.5
GAME_SD = 12.5


def pythag_pct(pf, pa, exp=PYTHAG_EXP):
    a, b = pf ** exp, pa ** exp
    return a / (a + b) if a + b else 0.5


def fpr(diff, gp, k=K_SHRINK):
    return diff * gp / (gp + k) if gp else 0.0


def true_pct(rating):
    return min(0.95, max(0.05, 0.5 + WINS_PER_POINT * rating))


def project_wins(w, gp, rating):
    return w + (SEASON_GAMES - gp) * true_pct(rating)


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def home_margin(r_home, r_away):
    return r_home - r_away + HCA


def home_win_prob(r_home, r_away):
    return phi(home_margin(r_home, r_away) / GAME_SD)


def add_model_fields(t):
    """t needs w, l, ppg, opp_ppg. Adds gp, pct, diff, xw, luck, fpr, proj."""
    gp = t["w"] + t["l"]
    t["gp"] = gp
    t["pct"] = t["w"] / gp if gp else 0.0
    t["diff"] = t["ppg"] - t["opp_ppg"]
    t["xw"] = gp * pythag_pct(t["ppg"], t["opp_ppg"])
    t["luck"] = t["w"] - t["xw"]
    t["fpr"] = fpr(t["diff"], gp)
    t["proj"] = project_wins(t["w"], gp, t["fpr"])
    return t
