"""What else an edit touches, found through the document-level links (indirect effects).

The router finds the sentences a prompt names. An edit also reaches sentences it never names, through
the chains of the document-level annotation:

  coreference   the other mentions of the same entity (a pronoun that loses its antecedent, a number
                repeated elsewhere, a description that no longer fits) and the events those mentions
                take part in
  same event    the other mentions of the same event
  temporal      the events ordered before / after / during the changed event; a removed event also
                breaks the order that held only through it (A before E, E before B: A before B)
  modal         the events whose modality depends on the changed event (it is their conceiver) and the
                modal-strength link of the changed event itself, which must follow a polarity change

`impact(document, tool, nodes)` returns the affected nodes with a severity and the chain that reaches
them. It only reads the document; nothing is changed. The links are silver (model annotations that no
person has reviewed), so every item is a warning to check, not a certainty.

    nodes = [(sentence index, variable)], the nodes the edit changes.
"""

ENTITY_TOOLS_THAT_DELETE = {"remove_subgraph", "delete_sentence"}
NEGATIVE = {
    "full-affirmative": "full-negative",
    "partial-affirmative": "partial-negative",
    "neutral-affirmative": "neutral-negative",
}
AFFIRMATIVE = {negative: positive for positive, negative in NEGATIVE.items()}


def impact(document, tool, nodes):
    """{"items": [...], "link_updates": [...], "sentences": {index: [severity, ...]}}.

    item: {index, sid, var, concept, relation (coref | same_event | temporal | modal), severity
    (update | check | dangling | broken | context), indirect (reached through more than one link), why,
    via (the links of the chain)}
    link_updates: {link, suggestion}: a modal link that should follow the edit
    """
    context = _Context(document, tool)
    for index, var in nodes:
        if _is_event(document.sentences[index], var):
            context.event(index, var)
        else:
            context.entity(index, var)
    items = _unique(context.items)
    sentences = {}
    for item in items:
        sentences.setdefault(item["index"], []).append(item["severity"])
    return {"items": items, "link_updates": context.link_updates, "sentences": sentences}


def insertion_impact(document, after):
    """The same shape as `impact`, for a sentence inserted after sentence `after` (-1: at the start), read from
    the document-level links. The new sentence sits between sentence `after` and the one that follows it, so
    what it can disturb is what those two were tied by:
    - a pronoun of the next sentence that refers back to an earlier sentence: the new sentence now comes
      between the pronoun and what it points to (check);
    - a temporal link between an event before the new sentence and one after it (check: the new event may
      belong in the middle, or the order may no longer be direct).
    Nothing is changed and the new sentence is not parsed here."""
    context = _Context(document, "insert_sentence")
    after_index, next_index = after, after + 1
    if next_index >= len(document.sentences):
        return {"items": [], "link_updates": [], "sentences": {}}
    for link in document.links:
        if link.kind == "coref" and link.rel == "same-entity":
            for pronoun, antecedent in ((link.src, link.tgt), (link.tgt, link.src)):
                if (
                    context.where.get(pronoun) == next_index
                    and 0 <= context.where.get(antecedent, -1) <= after_index
                    and context._node_kind(pronoun) == "pronoun"
                ):
                    context._add(
                        pronoun,
                        "coref",
                        "check",
                        "refers back past the new sentence: it may now read as something in it",
                        [context._text(link)],
                    )
        elif link.kind == "temporal":
            ends = (context.where.get(link.src, -1), context.where.get(link.tgt, -1))
            if min(ends) >= 0 and min(ends) <= after_index and max(ends) >= next_index:
                var = link.src if ends[0] >= next_index else link.tgt
                context._add(
                    var,
                    "temporal",
                    "check",
                    "its temporal link reaches over the place of the new sentence",
                    [context._text(link)],
                )
    # a pronoun of the next sentence whatever its links say (the document-level annotation may not link it)
    following = document.sentences[next_index]
    flagged = {item["var"] for item in context.items if item["relation"] == "coref"}
    for var, attributes in following.attrs.items():
        if ":refer-person" in attributes and var not in flagged:
            context._add(
                var,
                "coref",
                "check",
                "a pronoun right after the new sentence: it may now read as something in it",
                [],
            )
    items = _unique(context.items)
    sentences = {}
    for item in items:
        sentences.setdefault(item["index"], []).append(item["severity"])
    return {"items": items, "link_updates": [], "sentences": sentences}


def _is_event(sentence, var):
    return ":aspect" in sentence.attrs.get(var, {})


def _unique(items):
    seen, out = set(), []
    for item in items:
        key = (item["index"], item["var"], item["relation"], item["severity"], item["indirect"])
        if key not in seen:
            seen.add(key)
            out.append(item)
    return sorted(out, key=lambda x: (x["index"], x["var"], x["relation"]))


class _Context:
    def __init__(self, document, tool):
        self.document, self.tool = document, tool
        self.items, self.link_updates = [], []
        self.where = document.var2sent()
        self.deletes = tool in ENTITY_TOOLS_THAT_DELETE

    # ---- helpers ----
    def _add(self, var, relation, severity, why, via, indirect=False):
        index = self.where.get(var, -1)
        if index < 0:
            return
        sentence = self.document.sentences[index]
        self.items.append(
            {
                "index": index,
                "sid": sentence.sid,
                "var": var,
                "concept": sentence.nodes.get(var, ""),
                "relation": relation,
                "severity": severity,
                "indirect": indirect,
                "why": why,
                "via": via,
            }
        )

    def _text(self, link):
        return f"{link.src} {link.rel} {link.tgt}"

    def _node_kind(self, var):
        """name | pronoun | noun: how an entity is mentioned."""
        sentence = self.document.sentences[self.where[var]]
        if var in sentence.names:
            return "name"
        attributes = sentence.attrs.get(var, {})
        if ":refer-person" in attributes or sentence.nodes.get(var) in ("person", "thing"):
            return "pronoun"
        return "noun"

    def _participations(self, var):
        sentence = self.document.sentences[self.where[var]]
        return [
            f"{sentence.nodes.get(parent, parent)} ({role})"
            for parent, role in sentence.parents.get(var, [])
        ]

    # ---- entities: the coreference chain ----
    def entity(self, index, var):
        chain = self.document.coref_closure(var, {"same-entity"}) - {var}
        for mention in sorted(chain, key=lambda v: (self.where.get(v, -1), v)):
            if self.where.get(mention, -1) < 0:
                continue
            kind = self._node_kind(mention)
            via = [
                self._text(l)
                for l in self.document.links
                if l.kind == "coref" and mention in (l.src, l.tgt) and l.rel == "same-entity"
            ][:2]
            behind = self.where[mention] > index
            participates = self._participations(mention)
            detail = f" (it is {', '.join(participates)})" if participates else ""
            if self.deletes and kind == "pronoun" and behind:
                self._add(
                    mention,
                    "coref",
                    "dangling",
                    f"a pronoun that refers to the removed entity{detail}",
                    via,
                )
            elif self.deletes:
                self._add(
                    mention, "coref", "check", f"another mention of the removed entity{detail}", via
                )
            elif self.tool == "set_person_number" and kind == "pronoun":
                self._add(
                    mention,
                    "coref",
                    "update",
                    "must agree in person and number with the changed mention",
                    via,
                )
            elif self.tool in ("change_concept", "change_frame") and kind == "noun":
                self._add(
                    mention, "coref", "check", f"a description of the same entity{detail}", via
                )
            elif self.tool in ("change_concept", "change_frame"):
                self._add(
                    mention,
                    "coref",
                    "context",
                    f"the entity keeps taking part in what it did{detail}",
                    via,
                )
            elif self.tool == "set_quantity" and kind == "noun":
                self._add(mention, "coref", "check", "may repeat the changed amount", via)
            elif self.tool == "change_name" and kind == "noun":
                self._add(mention, "coref", "check", "a description of the renamed entity", via)
        if self.deletes:  # a removed person or thing that was the conceiver of other events
            self._modal(var)

    # ---- events: same event, time, modality ----
    def event(self, index, var):
        for mention in self.document.coref_closure(var, {"same-event"}) - {var}:
            severity = (
                "check" if self.deletes else "update" if self.tool == "set_polarity" else "check"
            )
            via = [
                self._text(l)
                for l in self.document.links
                if l.kind == "coref" and mention in (l.src, l.tgt)
            ][:2]
            self._add(mention, "same_event", severity, "another mention of the same event", via)
        self._temporal(var)
        self._modal(var)

    def _temporal(self, var):
        earlier, later, during = [], [], []
        for link in self.document.links:
            if link.kind != "temporal" or var not in (link.src, link.tgt):
                continue
            other = link.tgt if link.src == var else link.src
            if link.rel in ("overlap", "contained"):
                during.append((other, link))
            elif (link.rel == "after") == (link.src == var):  # var after other
                earlier.append((other, link))
            else:
                later.append((other, link))
        word = {"remove_subgraph": "broken", "delete_sentence": "broken"}.get(self.tool, "check")
        why = "its temporal link to the changed event" + (
            " is lost" if word == "broken" else " may no longer hold"
        )
        for other, link in earlier + later + during:
            self._add(other, "temporal", word, why, [self._text(link)])
        if self.deletes:  # the order that held only through the removed event
            for before, first in earlier:
                for after, second in later:
                    self._add(
                        after,
                        "temporal",
                        "broken",
                        f"it was ordered after {before} only through the removed event",
                        [self._text(first), self._text(second)],
                        indirect=True,
                    )

    def _modal(self, var):
        for link in self.document.links:
            if link.kind != "modal":
                continue
            if link.src == var:  # the changed node is the conceiver of other events
                severity = "broken" if self.deletes else "check"
                self._add(
                    link.tgt,
                    "modal",
                    severity,
                    "its modality is held by the changed event",
                    [self._text(link)],
                    True,
                )
            elif link.tgt == var and self.tool == "set_polarity":
                flipped = NEGATIVE.get(link.rel) or AFFIRMATIVE.get(link.rel)
                if flipped:
                    self.link_updates.append({"link": self._text(link), "suggestion": flipped})
            elif link.tgt == var and self.deletes:
                self.link_updates.append(
                    {"link": self._text(link), "suggestion": "remove this link"}
                )
