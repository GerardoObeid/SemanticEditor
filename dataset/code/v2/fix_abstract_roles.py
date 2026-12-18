"""Roles past the last one of an abstract predicate (guidelines table 3.5; e.g. have-mod-91 :ARG3): 35 roles in 34
expansion sentences, read one by one (2026-12-17). Second part of fix_abstract_arg0.py, same in-place writing.

    venv/bin/python dataset/code/v2/fix_abstract_roles.py [--apply --backup=FOLDER]

"lucky to", "famous for", "unique amongst"... had the complement as an invented :ARG3 of have-mod-91; where PropBank
has the adjective with that argument, the event takes the roleset (C13), as v3 does with perfect-02.
"""
import sys
from pathlib import Path

import fix_abstract_arg0 as Q
from fix_abstract_arg0 import A, B, C, F4


def pred(ev, frame, adj, comp, role):
    """have-mod-91 (ev) :ARG2 adj :ARG3 comp -> frame (ev) :role comp"""
    return [("del", ev, C, comp), ("rm", adj), ("con", ev, frame), ("add", ev, role, comp)]


OPS = {
    "d0635-s013": [("con", "s13h", "identity-91"), ("del", "s13h", C, "s13w"), ("to", "s13w", A, "s13t", "s13a2"), ("del", "s13w", ":mode", "interrogative")],
    "d0604-s010": pred("s10h", "lucky-02", "s10l", "s10h2", B),
    "d0709-s007": pred("s7h3", "differ-02", "s7d", "s7c2", C) + [("del", "s7c2", ":mod", "s7t2"), ("add", "s7h3", B, "s7t2"), ("add", "s7h3", ":degree", "intensifier")],
    "d0657-s006": [("del", "s6h", C, "s6a2"), ("del", "s6e", ":mod", "s6h2"), ("con", "s6a2", "have-degree-91"), ("con", "s6h2", "high"), ("del", "s6a2", A, "s6a"),
                   ("del", "s6a2", B, "s6o"), ("add", "s6a2", A, "s6e"), ("add", "s6a2", B, "s6h2"), ("add", "s6m2", ":instance", "more"),
                   ("add", "s6a2", C, "s6m2"), ("add", "s6a2", F4, "s6o")],
    "d0563-s039": [("ren", "s39h3", {C: B, F4: C})],
    "d0566-s025": pred("s25h", "perfect-02", "s25p2", "s25c", B),
    "d0588-s025": [("del", "s25h", C, "s25p2"), ("add", "s25k", ":purpose", "s25p2")],
    "d0054-s004": [("del", "s4h", F4, "s4f"), ("add", "s4s", ":mod", "s4f")],
    "d0099-s001": [("del", "s1h", F4, "s1c3")],
    "d0168-s006": [("ren", "s6h2", {F4: ":other-role"})],
    "d0499-s016": pred("s16h4", "fame-01", "s16f", "s16p3", B),
    "d0497-s001": [("rm", "s1i")],
    "d0516-s012": [("con", "s12h", "identity-91"), ("ren", "s12h", {C: B}), ("con", "s12p3", "monetary-quantity"), ("del", "s12p3", ":refer-number", "plural"),
                   ("add", "s12p4", ":instance", "peso"), ("add", "s12p3", ":unit", "s12p4")],
    "d0983-s028": [("con", "s28h", "have-role-91"), ("del", "s28h", B, "s28p"), ("add", "s28m5", ":mod", "s28p")],
    "d0998-s033": [("con", "s33h", "identity-91"), ("del", "s33h", A, "s33t2"), ("ren", "s33h", {C: A, F4: B}), ("add", "s33g", ":possessor", "s33t2")],
    "d0987-s014": [("rm", "s14t"), ("ren", "s14i", {B: A, C: B})],
    "d0976-s013": [("del", "s13h", B, "s13r"), ("ren", "s13h", {C: B}), ("add", "s13b", ":part-of", "s13r")],
    "d0976-s025": [("del", "s25h", A, "s25f"), ("ren", "s25h", {B: A, C: B}), ("add", "s25f", ":topic", "s25m2")],
    "d1034-s017": [("del", "s17h", C, "s17a"), ("add", "s17c", ":example", "s17a")],
    "d1034-s027": [("rm", "s27h3"), ("add", "s27r2", ":place", "s27a2")],
    "d0961-s019": pred("s19h", "exponential-01", "s19e", "s19l", B),
    "d0789-s016": [("del", "s16h", C, "s16g")],
    "d0744-s014": [("del", "s14h", B, "s14t2"), ("ren", "s14h", {C: B}), ("del", "s14m2", ":op1", "5"), ("add", "s14m2", ":op1", "s14t2"), ("add", "s14m2", ":op2", "5")],
    "d0792-s005": [("con", "s5h3", "have-degree-91")],
    "d0800-s001": pred("s1h", "thick-02", "s1t", "s1a", B),
    "d0808-s017": [("rm", "s17t"), ("ren", "s17h", {C: A})],
    "d0451-s010": pred("s10h", "down-03", "s10d", "s10p2", B),
    "d0031-s006": [("del", "s6i", C, "s6c2"), ("add", "s6c2", A, "s6b")],
    "d0461-s002": [("rm", "s2r"), ("add", "s2p2", ":ord", "s2o2")],
    "d0407-s021": pred("s21h", "friendly-01", "s21f", "s21t", B) + [("add", "s21h", ":degree", "intensifier")],
    "d0403-s036": pred("s36h", "unique-01", "s36u", "s36i", C),
    "d0403-s040": pred("s40h", "unique-01", "s40u", "s40i", C),
    "d0458-s029": [("del", "s29h", C, "s29p4"), ("del", "s29h", F4, "s29p5")] + [
        x for h, actor, part in (("s29h2", "s29p2", "s29p4"), ("s29h3", "s29p3", "s29p5")) for x in (
            ("add", h, ":instance", "have-role-91"), ("add", h, A, actor), ("add", h, C, part), ("add", h, ":aspect", "state"),
            ("add", h, ":modal-strength", "full-affirmative"))],
    "d0494-s001": [("del", "s1h", F4, "s1p2")],
}
# the event takes the alignment of the adjective it absorbs
ADJ = {sid: (next(o[1] for o in ops if o[0] == "con"), next(o[1] for o in ops if o[0] == "rm"))
       for sid, ops in OPS.items() if [o[0] for o in ops[:4]] == ["del", "rm", "con", "add"]}

Q.OPS, Q.WHOLE, Q.NOTE, Q.ADJ = OPS, {}, "abstract predicate: role outside its table", ADJ
Q.NEW_LINKS = {"d0458": [x for h in ("s29h2", "s29h3") for x in (
    {"event": h, "rel": "overlap", "other": "s29h"}, {"source": "author", "strength": "full-affirmative", "event": h})]}

if __name__ == "__main__":
    bk = next((Path(x.split("=", 1)[1]).expanduser() for x in sys.argv if x.startswith("--backup=")), None)
    if "--apply" in sys.argv and not bk:
        raise SystemExit("--apply needs --backup=FOLDER (outside the repository)")
    Q.main("--apply" in sys.argv, bk)
