"""The judge + repairer of repair_loop.polish backed by an Azure deployment instead of the
school-server GLM. Same prompts (judge.JUDGE_SYS / judge_msg, repair_loop.SYSTEM / repair_msg), same
loop, same gate.
Model(...) has .glm.judge(text, graph) and .repair(text, graph, errors, issues) like
repair_loop.Model. Real token use is summed in Model.tok and the cost in Model.usd (EUR for GPT-5.4
mini, see PRICE).
GPT-5 family deployments need max_completion_tokens, take no temperature, and bill reasoning tokens
as output: reasoning_effort is passed (default 'low'), with a fallback if the deployment rejects it.
Live only with UMR_LLM_LIVE=1."""

import json, os, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import repair_loop as R
import judge as I

S = R.S
PRICE = {
    "GPT-5.4-mini": {
        "in": 0.68,
        "cached": 0.07,
        "out": 4.04,
    },  # EUR per 1M tokens (Azure price list, Global)
    "gpt-4.1": {"in": 2.0, "cached": 0.5, "out": 8.0},
    "gpt-4.1-mini": {"in": 0.4, "cached": 0.1, "out": 1.6},
}


class Chat:
    def __init__(self, model="GPT-5.4-mini", effort="low", max_out=6000):
        self.c = S.Client().c
        self.model = model
        self.effort = effort
        self.max_out = max_out
        self.l = threading.Lock()
        self.tok = {"in": 0, "cached": 0, "out": 0, "reasoning": 0, "calls": 0}
        self.usd = 0.0
        self.use_effort = effort is not None

    def __call__(self, msgs):
        for a in range(8):
            kw = dict(
                model=self.model,
                messages=msgs,
                max_completion_tokens=self.max_out,
                response_format={"type": "json_object"},
            )
            if self.use_effort:
                kw["reasoning_effort"] = self.effort
            try:
                r = self.c.chat.completions.create(**kw)
            except Exception as e:
                s = str(e).lower()
                if "reasoning_effort" in s and self.use_effort:
                    self.use_effort = False
                    continue
                if a == 7 or not any(
                    x in s
                    for x in (
                        "429",
                        "rate",
                        "timed out",
                        "timeout",
                        "500",
                        "502",
                        "503",
                        "connection",
                    )
                ):
                    raise
                time.sleep(min(60, 2**a * 2))
                continue
            u = r.usage
            cached = getattr(getattr(u, "prompt_tokens_details", None), "cached_tokens", 0) or 0
            rs = getattr(getattr(u, "completion_tokens_details", None), "reasoning_tokens", 0) or 0
            P = PRICE[self.model]
            usd = (
                (u.prompt_tokens - cached) * P["in"]
                + cached * P["cached"]
                + u.completion_tokens * P["out"]
            ) / 1e6
            with self.l:
                self.tok["in"] += u.prompt_tokens
                self.tok["cached"] += cached
                self.tok["out"] += u.completion_tokens
                self.tok["reasoning"] += rs
                self.tok["calls"] += 1
                self.usd += usd
            return r.choices[0].message.content or ""


class _Judge:
    def __init__(self, owner):
        self.o = owner

    def judge(self, text, graph):
        msgs = [
            {"role": "system", "content": I.JUDGE_SYS},
            {"role": "user", "content": I.judge_msg(text, graph)},
        ]
        try:
            raw = self.o.chat(msgs)
        except Exception as e:
            return {"verdict": "call_error", "errors": [], "raw": str(e)[:200]}
        try:
            d = I.parse_json(raw)
            return {"verdict": d.get("verdict"), "errors": d.get("errors") or []}
        except Exception:
            return {"verdict": "parse_error", "errors": [], "raw": raw[:300]}


class Model:
    def __init__(self, model="GPT-5.4-mini", effort="low"):
        self.chat = Chat(model, effort)
        self.glm = _Judge(self)

    @property
    def usd(self):
        return self.chat.usd

    @property
    def tok(self):
        return self.chat.tok

    def repair(self, text, graph, errors, issues):
        msgs = [
            {"role": "system", "content": R.SYSTEM},
            {"role": "user", "content": R.repair_msg(text, graph, errors, issues)},
        ]
        try:
            return json.loads(self.chat(msgs))["graph"]
        except Exception:
            return None
