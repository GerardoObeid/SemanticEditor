"""Second opinion for a doubt (for the agents and for you). One question in, a short JSON answer
out. Keys come from the shell or from the project .env
(only GEMINI_API_KEY, EURECOM_LLM_KEY, EURECOM_LLM_URL are read; values are never printed or
logged). Every call is logged WITHOUT the key in data/v1/fix/second_opinion_log.jsonl
and the total is capped (--cap, default 60 calls) so a loop cannot run away.
    venv/bin/python -B dataset/code/improve/ask_second.py gemini "question with the sentence, the graph part and the options"
    venv/bin/python -B dataset/code/improve/ask_second.py glm    "..."
Answer: {"answer": "<the choice>", "reason": "<one sentence>"}"""

import json, os, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DG = HERE.parents[1]
ROOT = DG.parent
LOG = DG / "data/v1/fix/second_opinion_log.jsonl"
for line in (ROOT / ".env").read_text().splitlines() if (ROOT / ".env").exists() else []:
    k, _, v = line.partition("=")
    if k.strip() in ("GEMINI_API_KEY", "EURECOM_LLM_KEY", "EURECOM_LLM_URL") and not os.environ.get(
        k.strip()
    ):
        os.environ[k.strip()] = v.strip().strip('"').strip("'")
SYS = (
    'You advise on PropBank frames and roles for UMR sentence graphs. Answer the question in JSON: {"answer": "<your choice, short>", "reason": "<one sentence>"}. '
    'Base the choice on what the sentence means and on the role descriptions given. If you cannot tell, answer "unsure".'
)
prov, q = sys.argv[1], sys.argv[2]
cap = int(sys.argv[sys.argv.index("--cap") + 1]) if "--cap" in sys.argv else 60
n = sum(1 for _ in open(LOG)) if LOG.exists() else 0
if n >= cap:
    sys.exit(f"cap of {cap} second-opinion calls reached")
if prov == "gemini":
    sys.path.insert(0, str(HERE))
    from llm_providers import Gemini

    out = Gemini("gemini-3.5-flash-lite")(
        [{"role": "system", "content": SYS}, {"role": "user", "content": q}]
    )
elif prov == "glm":
    from openai import OpenAI

    if not os.environ.get("EURECOM_LLM_KEY"):
        sys.exit("EURECOM_LLM_KEY is not available")
    c = OpenAI(
        base_url=os.environ.get("EURECOM_LLM_URL", "https://llm.tools.eurecom.fr/v1"),
        api_key=os.environ["EURECOM_LLM_KEY"],
        timeout=120,
        max_retries=1,
    )
    r = c.chat.completions.create(
        model="glm-5.3-flash",
        messages=[{"role": "system", "content": SYS}, {"role": "user", "content": q}],
        temperature=0,
        max_tokens=800,
        extra_body={"reasoning_effort": "low"},
    )
    out = r.choices[0].message.content or ""
else:
    sys.exit("provider: gemini or glm")
LOG.parent.mkdir(exist_ok=True)
open(LOG, "a").write(
    json.dumps(
        {"t": int(time.time()), "provider": prov, "q": q[:200], "a": out[:300]}, ensure_ascii=False
    )
    + "\n"
)
print(out)
