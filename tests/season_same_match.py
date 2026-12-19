"""A match recorded more than once (the same "match_id" in capture.json) counts once in the season, and the helper's game
list says which recording counts. In a temporary game folder with made-up summaries: no recording or ROM needed.

python tests/season_same_match.py"""
import json
import os
import sys
import tempfile
from pathlib import Path

HOME = Path(tempfile.mkdtemp(prefix="nhl94_same_match_"))
os.environ["NHL94_HOME"] = str(HOME)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import nhl94_helper as H  # noqa: E402
import season  # noqa: E402

failed = 0


def check(ok, what):
    global failed
    failed += not ok
    print("ok  " if ok else "FAIL", what, flush=True)


assert season.MATCHES == HOME / "matches" and H.ROOT == HOME, "not in the temporary folder"
season.heat_file = lambda name: None


def add(name, match_id=None, mode=None, whole=True, seconds=900, **more):
    (HOME / "captures" / name).mkdir(parents=True)
    (HOME / "matches").mkdir(exist_ok=True)
    info = {**({"match_id": match_id} if match_id else {}), **({"source": {"mode": mode}} if mode else {}), **more}
    (HOME / "captures" / name / "capture.json").write_text(json.dumps(info))
    (HOME / "matches" / f"{name}.js").write_text("{}")
    s = {"v": season.VERSION, "name": name, "date": name, "system": "genesis", "rom": "x", "abbr": ["AAA", "BBB"],
         "score": [1, 0], "overtime": False, "finished": whole, "fromStart": True, "seconds": seconds}
    (HOME / "matches" / f"{name}.summary.json").write_text(json.dumps(s))
    H.save_index(H.load_index() + [{"name": name, "date": name}])


def state():
    """(the games in season.js, the list's marks)"""
    text = (HOME / "matches" / "season.js").read_text(encoding="utf-8")
    games = json.loads(text[text.index("{"):text.rindex("}") + 1])["games"]
    return {g["name"] for g in games}, {g["name"]: g["sameMatch"] for g in H.load_index() if "sameMatch" in g}


add("r1"), add("r2")                                            # RetroArch's: no ID, never the same match
add("a_replay", "A", "replay"), add("b_live", "A", "watch")     # both whole: the live one
add("c_live", "C", "watch", False, 500), add("d_replay", "C", "replay")      # the live one cut short: the replay
add("e_part", "E", "watch", False, 300), add("f_part", "E", "watch", False, 600)     # two parts: the longer
add("g_bad", "G", "watch", unreliable="resynced"), add("h_replay", "G", "replay")    # unreliable: the other, no mark
add("i_one", "I", "local"), add("j_two", "I", "local"), add("k_three", "I", "local")     # three times: the first
same = H.update_season()
counted, marks = state()
check(counted == {"r1", "r2", "b_live", "d_replay", "f_part", "h_replay", "i_one"}, f"each match counts once: {sorted(counted)}")
want = {"a_replay": "b_live", "c_live": "d_replay", "e_part": "f_part", "j_two": "i_one", "k_three": "i_one"}
check(marks == want and same == want, f"the game list says which recording counts: {marks}")
H.save_index([g for g in H.load_index() if g["name"] != "b_live"])
(HOME / "matches" / "b_live.js").unlink()
H.update_season()
counted, marks = state()
check("a_replay" in counted and "a_replay" not in marks, "the counted recording deleted: the other one counts, its mark gone")
print(f"{failed} failed" if failed else "all passed")
sys.exit(1 if failed else 0)
