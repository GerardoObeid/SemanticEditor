"""The two guideline texts and their fingerprints. Nothing is condensed here: the condensation for
the small model (experiment 04) must be written once, with the same length budget for both, and
recorded in that experiment's config."""

import hashlib

from config import ROOT

G_OURS = ROOT / "dataset/guidelines/OUR_GUIDELINES.md"
G_OFFICIAL = ROOT / "dataset/guidelines/sources/umr_guidelines_0.9.md"


def read(path):
    return path.read_text()


def describe():
    out = {}
    for name, path in (("G-ours", G_OURS), ("G-official", G_OFFICIAL)):
        text = read(path)
        out[name] = {"path": str(path.relative_to(ROOT)), "words": len(text.split()),
                     "sha256": hashlib.sha256(text.encode()).hexdigest()}
    return out


if __name__ == "__main__":
    for k, v in describe().items():
        print(k, v)
