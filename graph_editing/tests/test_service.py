"""The editor service (serving/editor/app.py): /preview, /apply and /insert, called as the platform calls them.

    venv/bin/python -m pytest graph_editing/tests/test_service.py

The small language model that writes negations is switched off here (EDITOR_WRITER empty), so renames
and numbers are previewed and nothing needs a model besides the embedding model.
"""

import os
import sys
from pathlib import Path

import pytest

os.environ["EDITOR_WRITER"] = ""
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "serving" / "editor"))
fastapi_testclient = pytest.importorskip("fastapi.testclient")
import app as service  # noqa: E402

from graph_editing.graph import dataset  # noqa: E402

CLIENT = fastapi_testclient.TestClient(service.app)


def request(doc_id, **extra):
    document = dataset.load_document(doc_id)
    sentences = [
        {
            "text": s.text,
            "penman": s.graph,
            "id": s.sid,
            "alignment": {k: list(v) for k, v in s.align.items()},
        }
        for s in document.sentences
    ]
    return {"sentences": sentences, "analysis": dataset.annotation(doc_id), **extra}


def accepted(preview):
    return [
        {"index": p["index"], "op": p["op"], "text_patches": p["text_patches"]}
        for p in preview["edits"][0]["previews"]
    ]


def test_preview_echoes_the_version_and_gives_a_hash_the_apply_can_check():
    body = request("d0025", prompt="Replace Mousepox with smallpox everywhere", version="v7")
    answer = CLIENT.post("/preview", json=body).json()
    assert answer["version"] == "v7" and answer["document_hash"] and answer["applied"] is False
    item = answer["edits"][0]["previews"][0]
    assert item["graph_diff"]["changed"] == [
        {"var": "s1d", "what": "name", "from": "Mousepox", "to": "Smallpox"}
    ]
    assert item["op"]["tool"] == "change_name" and item["text_patches"]


def test_apply_returns_the_new_state_and_stores_nothing():
    body = request("d0025", prompt="Replace Mousepox with smallpox everywhere")
    preview = CLIENT.post("/preview", json=body).json()
    apply_body = request(
        "d0025", accepted=accepted(preview), version="v7", document_hash=preview["document_hash"]
    )
    answer = CLIENT.post("/apply", json=apply_body).json()
    assert (
        answer["applied"]
        and answer["version"] == "v7"
        and answer["document_hash"] != preview["document_hash"]
    )
    assert answer["sentences"][0]["text"].startswith("Smallpox is a viral disease")
    assert len(answer["sentences"]) == len(body["sentences"]) and answer["changes"]
    again = CLIENT.post(
        "/preview", json=body
    ).json()  # the service kept nothing: the same document gives the same preview
    assert again["document_hash"] == preview["document_hash"]


def test_a_document_that_moved_since_the_preview_is_refused_with_409():
    preview = CLIENT.post(
        "/preview", json=request("d0025", prompt="Replace Mousepox with smallpox everywhere")
    ).json()
    stale = request("d0025", accepted=accepted(preview), document_hash="0" * 16)
    assert CLIENT.post("/apply", json=stale).status_code == 409


def test_bad_requests_are_refused_with_422():
    preview = CLIENT.post(
        "/preview", json=request("d0025", prompt="Replace Mousepox with smallpox everywhere")
    ).json()
    wrong_index = request(
        "d0025",
        accepted=[
            {"index": 999, "op": {"tool": "change_name", "node": "x", "args": {"name": "A"}}}
        ],
    )
    assert CLIENT.post("/apply", json=wrong_index).status_code == 422
    broken = request("d0025", accepted=accepted(preview))
    broken["sentences"][0]["penman"] = "(a / b"
    assert CLIENT.post("/apply", json=broken).status_code == 422
    assert CLIENT.post("/preview", json=request("d0025", prompt="  ")).status_code == 422


def test_insert_takes_the_graph_from_the_callers_parser():
    graph = '(a / visit-01 :ARG0 (p / person :name (n / name :op1 "JWHO")) :ARG1 (c / city) :aspect performance :modal-strength full-affirmative)'
    body = request("d0036", after=4, text="JWHO visited the city.", graph=graph)
    answer = CLIENT.post("/insert", json=body).json()
    new = answer["sentences"][answer["new_index"]]
    assert answer["new_index"] == 5 and new["text"] == "JWHO visited the city." and new["changed"]
    assert len(answer["sentences"]) == len(body["sentences"]) + 1
    assert set(new["alignment"]) and any(
        l["event"] in new["penman"] for l in answer["analysis"]["modal"]
    )
    assert CLIENT.post("/insert", json={**body, "graph": ""}).status_code == 422
