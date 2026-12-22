"""The recap prints every shot at the second the NHL feed lists it."""
import ast, pathlib

SRC = pathlib.Path(__file__).resolve().parents[1] / "nhl/game/recap.py"
fn = next(n for n in ast.parse(SRC.read_text()).body if isinstance(n, ast.FunctionDef) and n.name == "clock")
ns = {}
exec(compile(ast.Module([fn], []), str(SRC), "exec"), ns)


def test_every_second_of_every_period():
    for per, name in enumerate(["1st", "2nd", "3rd", "OT"]):
        for t in range(1, 1201 if per < 3 else 301):
            minute = per * 20 + t // 60 + (t % 60) / 60      # how gamedata.py builds it
            assert ns["clock"](minute) == f"{name} {t // 60}:{t % 60:02d}"
