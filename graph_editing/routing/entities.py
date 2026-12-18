"""Entity spans of a prompt from GLiNER (zero-shot named-entity recognition).

spaCy reads the prompt's syntax (which word is old, which is new); it does not recognise entities
(its NER is switched off) and a new name has nothing in the graph to match, so a multi-word new name
("Anna Reyes") arrives as separate unknown words. GLiNER finds those spans and types them, and is
used as a second reader when the syntax cannot tell the old name from the new one.

The model is optional: without the `gliner` package or the cached model (urchade/gliner_medium-v2.1)
`prompt_entities` returns an empty list and the editor works as before.
"""

MODEL = "urchade/gliner_medium-v2.1"
LABELS = ["person", "organization", "location", "disease", "product", "event", "work of art"]
_model = {}


def _load():
    if "model" not in _model:
        try:
            from gliner import GLiNER

            _model["model"] = GLiNER.from_pretrained(MODEL)
        except Exception:  # package or weights not available: run without it
            _model["model"] = None
    return _model["model"]


def prompt_entities(prompt, threshold=0.4):
    """[(text, label, score)] of the entities of the prompt, in reading order."""
    model = _load()
    if model is None:
        return []
    found = model.predict_entities(prompt, LABELS, threshold=threshold)
    return [(e["text"], e["label"], e["score"]) for e in sorted(found, key=lambda e: e["start"])]
