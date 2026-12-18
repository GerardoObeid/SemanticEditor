"""Data model shared by every stage: what the router returns and what later stages consume."""

from dataclasses import asdict, dataclass, field
import json


@dataclass
class Site:
    """A node where the tool can act."""

    sent_idx: int
    var: str
    concept: str


@dataclass
class Target:
    """One sentence the edit involves, with why."""

    sent_idx: int
    # "direct" (named by the prompt) | "linked" (reached through coref/temporal/modal) | "anchor"
    # (where to insert)
    role: str
    reasons: list = field(default_factory=list)
    nodes: list = field(default_factory=list)  # matched node variables
    score: float = 0.0


@dataclass
class Edit:
    """One ATOMIC request (clause of the prompt) = the best tool + alternatives + where it can
    act."""

    tool: str  # key of tools.TOOLS
    request: str
    targets: list = field(default_factory=list)  # [Target]
    # [Site]: nodes of the targets where `tool` applies (empty for sentence/document tools)
    sites: list = field(default_factory=list)
    alternatives: list = field(default_factory=list)  # [(tool, score)] next best
    preserve: list = field(default_factory=list)  # sentence idx that must stay verbatim
    confidence: float = (
        0.0  # calibrated probability that `tool` is the right tool (cli/calibrate.py)
    )
    # how firmly the sentences are tied to the prompt: strong (a name, number, concept, entity, frame or
    # position of the prompt was found), weak (only similarity) or none
    grounding: str = ""
    needs_clarification: str = ""
    notes: list = field(default_factory=list)
    # what the prompt talks about in the graph: [{span, kind, item, score, how, nodes}]
    grounded: list = field(default_factory=list)
    # spans of the prompt that ground nowhere (new material: xray, smallpox, 300)
    novel: list = field(default_factory=list)


@dataclass
class EditPlan:
    prompt: str
    doc_id: str
    edits: list = field(default_factory=list)
    source: str = "semantic"  # "semantic" | "llm+semantic"
    notes: list = field(default_factory=list)

    def to_json(self, **kw):
        return json.dumps(asdict(self), ensure_ascii=False, **kw)
