"""ESPN's play wording leaves "three point" out of running, bank, fadeaway and turnaround threes ("makes 22-foot running jump shot"). Say it.
1,248 made threes by Dec 28, 2026 read like twos; one cost the Trail Blazers at Nets recap a card (Dec 30, 2026)."""


def say_three(plays):
    """The same table with "three point" in the text of every made three that lacks it."""
    t = plays.text.astype(str); vague = (plays.scoring.astype(str) == "True") & (plays.value == 3) & t.str.contains(" makes ") & ~t.str.contains("three", case=False)
    out = plays.copy(); out.loc[vague, "text"] = t[vague].str.replace(r"( makes \d+-foot) ", r"\1 three point ", regex=True)
    return out
