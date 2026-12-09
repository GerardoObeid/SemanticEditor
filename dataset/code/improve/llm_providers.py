"""Interchangeable chat clients for the audit / verify / repair tools. Same interface as
azure_judge.Chat: chat(msgs) -> JSON text; .usd (EUR, 0 when unknown); .tok = {'in','out','calls'}.
Keys come ONLY from environment variables (GEMINI_API_KEY here); nothing is written to disk. Gemini
has no price in this project: its cost is tracked in tokens and calls (and 429 answers are counted
to learn the real daily limit).
    chat = make_chat("gemini", "gemini-3.5-flash-lite")      # or make_chat("azure", "GPT-5.4-mini", effort="medium")
"""

import json, os, threading, time, urllib.request, urllib.error


class Gemini:
    def __init__(self, model="gemini-3.5-flash-lite", pause=0.5, max_out=16000):
        if not os.environ.get("GEMINI_API_KEY"):
            raise SystemExit(
                "GEMINI_API_KEY is not set in this shell (export it; it is never written to disk)"
            )
        self.model, self.pause, self.max_out = model, pause, max_out
        self.lock = threading.Lock()
        self.tok = {"in": 0, "out": 0, "calls": 0, "n429": 0, "n503": 0}
        self.usd = 0.0
        self.last = 0.0

    def __call__(self, msgs):
        system = "\n".join(m["content"] for m in msgs if m["role"] == "system")
        user = "\n\n".join(m["content"] for m in msgs if m["role"] != "system")
        payload = {
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json",
                "maxOutputTokens": self.max_out,
            },
        }
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        )
        err = None
        for a in range(7):
            with self.lock:  # gentle pacing between calls
                w = self.pause - (time.time() - self.last)
                if w > 0:
                    time.sleep(w)
                self.last = time.time()
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode(),
                headers={
                    "x-goog-api-key": os.environ["GEMINI_API_KEY"],
                    "Content-Type": "application/json",
                },
            )
            try:
                r = json.load(urllib.request.urlopen(req, timeout=240))
                u = r.get("usageMetadata", {})
                with self.lock:
                    self.tok["in"] += u.get("promptTokenCount", 0)
                    self.tok["out"] += u.get("candidatesTokenCount", 0) + u.get(
                        "thoughtsTokenCount", 0
                    )
                    self.tok["calls"] += 1
                return r["candidates"][0]["content"]["parts"][0]["text"]
            except urllib.error.HTTPError as e:
                err = e.code
                body = e.read()[:200]
                with self.lock:
                    if e.code == 429:
                        self.tok["n429"] += 1
                    if e.code == 503:
                        self.tok["n503"] += 1
                if e.code not in (429, 500, 503):
                    raise RuntimeError(f"gemini {e.code}: {body}")
                time.sleep(min(90, 5 * 2**a))
            except Exception as e:
                err = str(e)[:100]
                time.sleep(min(60, 3 * 2**a))
        raise RuntimeError(f"gemini failed after retries: {err}")


class Glm:
    """School server (EURECOM_LLM_KEY from the environment, never on disk), model glm-5.3-flash,
    same interface as Gemini."""

    def __init__(self, model="glm-5.3-flash", effort="low", max_out=16000):
        if not os.environ.get("EURECOM_LLM_KEY"):
            raise SystemExit(
                "EURECOM_LLM_KEY is not set in this shell (export it; it is never written to disk)"
            )
        from openai import OpenAI

        self.c = OpenAI(
            base_url=os.environ.get("EURECOM_LLM_URL", "https://llm.tools.eurecom.fr/v1"),
            api_key=os.environ["EURECOM_LLM_KEY"],
            timeout=300,
            max_retries=0,
        )
        self.model, self.effort, self.max_out = model, effort, max_out
        self.tok = {"in": 0, "out": 0, "calls": 0}
        self.usd = 0.0

    def __call__(self, msgs):
        err = None
        for a in range(5):
            try:
                r = self.c.chat.completions.create(
                    model=self.model,
                    messages=msgs,
                    temperature=0,
                    max_tokens=self.max_out,
                    extra_body={"reasoning_effort": self.effort},
                )
                u = r.usage
                self.tok["in"] += u.prompt_tokens
                self.tok["out"] += u.completion_tokens
                self.tok["calls"] += 1
                return r.choices[0].message.content or ""
            except Exception as e:
                err = str(e)[:100]
                time.sleep(min(60, 5 * 2**a))
        raise RuntimeError(f"glm failed after retries: {err}")


def make_chat(provider, model=None, effort="medium", max_out=9000):
    if provider == "gemini":
        return Gemini(model or "gemini-3.5-flash-lite")
    if provider == "glm":
        return Glm(model or "glm-5.3-flash")
    import azure_judge as AZ

    return AZ.Chat(model or "GPT-5.4-mini", effort, max_out)
