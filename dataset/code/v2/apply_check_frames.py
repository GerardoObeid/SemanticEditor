"""check-00 / check_in-00 -> PropBank rolesets, after check.xml was added to the inventory (2026-12-14).

propbank/data/frames.jsonl had no `check` rolesets: check.xml is malformed upstream (a stray </rel> in an
example) and extract_frames.py skipped it. The 10 missing rolesets were added; this script gives the 57
check-00/check_in-00 nodes their sense, read occurrence by occurrence (default check-01 "examine").

    venv/bin/python dataset/code/v2/apply_check_frames.py [--apply]
"""
import json, shutil, sys
from pathlib import Path
import penman
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_v2 as G  # noqa: E402
from apply_lemma00 import transform  # noqa: E402

D = HERE.parents[2] / "dataset/data"
SENSE = {  # (id, var): (roleset, role map); everything else: check-01, roles unchanged
    ("d0184-s072", "s72c2"): ("check-08", {}),            # keep ... in check
    ("d0011-s002", "s2c"): ("check_out-05", {}),           # check out some attractions
    ("d0810-s004", "s4c2"): ("check_out-05", {}),          # check them out
    ("d0812-s016", "s16c"): ("check_out-05", {}),          # check out this transit hub
    ("d0765-s006", "s6c"): ("check_in-02", {":ARG0": ":ARG1", ":ARG1": ":ARG2"}),  # they checked into their hotel
    ("d0331-s021", "s21c"): ("check_up-06", {}),           # checking up on my girls
    ("d0601-s017", "s17c"): ("check-03", {}),              # check the 'Like a USB flash drive' option
    ("d0098-s027", "s27c3"): ("check-03", {}),             # checking the box
    ("d0009-s021", "s21c"): ("check_in-04", {}),           # check in periodically
    ("d0571-s036", "s36c"): ("check_in-04", {}),           # regular check-ins
}


def main(apply):
    total = 0
    for name, path, key, indent in (("v3", D / "v3/reviewed/sentences.jsonl", "sent_id", 4),
                                    ("expansion", D / "v3/expansion/model_output/sentences.jsonl", "uid", -1)):
        rows = [json.loads(l) for l in open(path)]
        n = 0
        for s in rows:
            g = s.get("graph")
            if s.get("excluded") or not g or "check" not in g:
                continue
            notes = []
            for v, _, c in penman.decode(g).instances():
                if str(c) not in ("check-00", "check_in-00"):
                    continue
                fr, rm = SENSE.get((s[key], v), ("check-01", {}))
                new, why = transform(g, v, fr, rm, indent)
                if why or set(G.check(new)) - set(G.check(g)) - {"frame_unknown"}:
                    print("not applied", s[key], v, why)
                    continue
                g = new
                notes.append(f"{v}: {c} -> {fr}")
            if notes:
                n += 1
                s["graph"] = g
                note = "check rolesets added to the inventory: " + "; ".join(notes)
                if name == "v3":
                    ch = s.get("v3_changes") or []
                    s["v3_changes"] = ([ch] if isinstance(ch, str) else ch) + [note]
                else:
                    s["check_frames"] = note
        print(name, n, "sentences")
        total += n
        if apply and name == "expansion":  # through the usual merge, so umr_txt is written again
            out = D / "v3/expansion/work/check_apply"
            out.mkdir(exist_ok=True)
            with open(out / "out_00.jsonl", "w") as f:
                for s in rows:
                    if s.get("check_frames"):
                        f.write(json.dumps({"uid": s["uid"], "graph": s["graph"]}, ensure_ascii=False) + "\n")
            print("run apply_expansion_polish.py --dir=check_apply")
        elif apply:
            Path(path.parent.joinpath("history", "sentences.before_check.jsonl")).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, path.parent.joinpath("history", "sentences.before_check.jsonl"))
            with open(path, "w") as f:
                for s in rows:
                    f.write(json.dumps(s, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main("--apply" in sys.argv)
