"""Render the "The Eric Equation vs. The Math" strip for one game: the model's score pick, Eric's, the final, and the
season scoreboard. One font (Inter), no charts, team names in team colors passed in by the caller.

    from eric_strip import render
    render(out_png, matchup, model, eric, final, board)   # each of model/eric/final = (winner, wscore, loser, lscore, hex color) or None
"""
import pathlib, subprocess, tempfile


def _col(title, t, empty="Not played yet"):
    if not t: return f'<div><div class="k">{title}</div><b style="font-size:40px">{empty}</b></div>'
    w, ws, l, ls, c = t
    return f'<div><div class="k">{title}</div><b style="font-size:40px;color:{c}">{w} {ws}</b><br>{l} {ls}</div>'


def render(out, matchup, model, eric, final, board):
    html = f"""<html><body style="margin:0;width:1440px;height:520px;background:#f3efe6;font-family:Inter,Arial,sans-serif;color:#1c1a16">
<style>.k{{font-size:22px;font-weight:700;color:#444;letter-spacing:.1em}}</style>
<div style="padding:34px 40px 10px;border-bottom:4px double #1c1a16;font-size:56px;font-weight:800">The Eric Equation vs. The Math</div>
<div style="display:grid;grid-template-columns:300px 1fr 1fr 1fr;padding:26px 40px;font-size:30px;border-bottom:1px solid #cfc8b8;align-items:center">
<div class="k">{matchup.upper()}</div>{_col("THE MATH", model, "No pick saved")}{_col("THE ERIC EQUATION", eric)}{_col("FINAL", final)}</div>
<div style="display:flex;gap:70px;padding:26px 40px;align-items:baseline;white-space:nowrap;font-size:60px;font-weight:800;color:#b5361b">
<span>Math {board['math']}</span><span>Equation {board['eric']}</span><span style="font-size:26px;font-weight:500;color:#555">Season, same games.</span></div>
<div style="padding:0 40px;font-size:20px;color:#555">The Fine Print is not a betting service. Data: nflverse.</div></body></html>"""
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "s.html"; p.write_text(html)
        exe = "google-chrome" if subprocess.run(["which", "google-chrome"], capture_output=True).returncode == 0 else "/opt/pw-browsers/chromium"
        subprocess.run([exe, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                        "--window-size=1440,520", f"--screenshot={out}", p.as_uri()], check=True, capture_output=True)
