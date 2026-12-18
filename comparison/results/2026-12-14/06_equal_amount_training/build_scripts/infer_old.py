"""Inference of an older adapter on T-ours (trainsets/sentence/ours_test.jsonl); trainer decoding."""
import dataclasses, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[5] / "training"))
from umr_training import devices, jsonl
from umr_training.graphs import Inventory
from sentence_parser import data, model as model_lib, scores
from sentence_parser.config import Config
from sentence_parser.decoding import generate
adapter, out, beams = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 1
ROOT = Path(__file__).resolve().parents[5]
rows = jsonl.read(ROOT / "trainsets/sentence/ours_test.jsonl")
dev = devices.pick_device(); amp = devices.amp_mode(dev)
tok, model = model_lib.load_for_inference(adapter, dev, amp)
cfg = dataclasses.replace(Config(), gen_batch=4, beams=beams, max_new_tokens=1100)
inv = Inventory(str(ROOT / "umr_curated/data/inventory.jsonl"))
ex = data.prompt_examples(tok, [r["text"] for r in rows])
t = time.time()
raw, con, txt = generate(model, tok, ex, cfg, dev, inv, amp, "T-ours")
v2 = {x["uid"]: x["gold"] for x in jsonl.read(ROOT / "models/sentence_parser/2026-12-11_v2/predictions.jsonl")}
golds = [v2[r["uid"]] for r in rows]
res = scores.score_split(raw, con, golds, inv)
out.parent.mkdir(parents=True, exist_ok=True)
with open(out, "w") as f:
    for r, g, a, b, c in zip(rows, golds, raw, con, txt):
        f.write(json.dumps({"uid": r["uid"], "text": r["text"], "gold": g, "raw": a, "constrained": b, "generated": c}, ensure_ascii=False) + "\n")
summ = {k: res[k] for k in ("raw", "constrained")}
summ["minutes"] = round((time.time() - t) / 60, 1); summ["beams"] = beams
Path(str(out) + ".metrics.json").write_text(json.dumps(summ, indent=1))
print(json.dumps(summ)[:1500])
