"""Pack the node states of layer 16 for every sentence into one file (225 MB, git-ignored):

    python -m doc_coref.pack_features --shards DIR_WITH_dev.pt_ours_test.pt_train_*.pt --out doc_coref/features_L16.pt
"""

import argparse
import glob
from pathlib import Path

import torch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shards", required=True)
    ap.add_argument("--layer", type=int, default=0, help="index among the extracted layers (0 = hidden state 16)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--spans-out", default="", help="also write the mean word state of each node's aligned span")
    a = ap.parse_args()
    out, spans = {}, {}
    for path in sorted(glob.glob(str(Path(a.shards) / "*.pt"))):
        for it in torch.load(path, weights_only=False)["items"]:
            out[it["uid"]] = it["nodes"][:, a.layer].clone()
            if a.spans_out:
                words = it["words"][:, a.layer].float()
                m = torch.zeros(len(it["labels"]), words.shape[1])
                for i, (first, last) in enumerate(it["labels"]):
                    if first > 0:  # 1-based inclusive span, 0 = no word
                        m[i] = words[first - 1 : last].mean(0)
                spans[it["uid"]] = m.half()
        print(path, len(out), flush=True)
    torch.save(out, a.out)
    if a.spans_out:
        torch.save(spans, a.spans_out)
    print("saved", a.out, len(out), "sentences")


if __name__ == "__main__":
    main()
