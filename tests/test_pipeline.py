import json
from pathlib import Path

import pytest
from google.genai import types

from edith.documents import UserError, extract
from edith.gemini import SCHEMA, Budget, checked, read_units, safe_error
from edith.search import Index, retrieve, tokens
from edith.workspace import search_query

ROOT = Path(__file__).parents[1]
docs = [
    d
    for name in ("Atlas.pdf", "Beacon.pdf")
    for d in extract(name, (ROOT / "samples" / name).read_bytes()).chunks
]


def test_chroma_scoping_isolation_and_ranking():
    # Real word-count vectors test Chroma without invoking an external model.
    terms = sorted(set(tokens(" ".join(d.page_content for d in docs))))

    def counts(texts):
        return [[tokens(t).count(word) for word in terms] for t in texts]

    a, b = Index(), Index()
    try:
        assert a.collection.name != b.collection.name
        ranked = retrieve(a, docs, "loan period", counts)
        assert ranked[0].metadata["page"] == 2 and ranked[0].metadata["source"] == "Beacon.pdf"
        a.sync(docs, counts)
        b.sync(docs[:3], counts)
        assert a.collection.count() == 6 and b.collection.count() == 3
        loan = counts(["loan"])[0]
        exact = a.exact_rank(loan, {d.id: d for d in docs})
        assert exact[0].metadata["source"] == "Beacon.pdf"
        scoped = a.rank(loan, docs[:3])
        assert {d.metadata["source"] for d in scoped} == {"Atlas.pdf"}
        assert len(scoped) == 3
        assert len(retrieve(a, docs, "summary of projects", counts, True)) == 6
        a.close()
        assert b.collection.count() == 3
    finally:
        a.close()
        b.close()


def test_parser_checks_against_real_pdf_text():
    quote = "The Atlas pilot budget is USD 48,000."
    item = {"id": 2, "text": quote, "quote": quote}
    data = json.dumps([item, item])
    units = list(read_units(iter(data), docs))
    assert len(units) == 2 and units[0].source.file == "Atlas.pdf"
    assert units[0].source.page == 2 and units[0].source.quote == quote
    for changes in (
        {"id": 0},
        {"id": True},
        {"id": 8},
        {"id": 4},
        {"quote": "x" * 12},
        {"text": "1000"},
        {"text": "wrong.pdf"},
        {"text": "page 6"},
        {"text": "[7]"},
    ):
        assert checked(item | changes, docs) is None
    assert not list(read_units(["[]"], docs))
    with pytest.raises(UserError):
        list(read_units([data[:-1]], docs))


def test_budget_and_sanitization():
    for budget in (Budget(2, 10), Budget(10, 2)):
        budget.charge()
        budget.charge()
        with pytest.raises(UserError):
            budget.charge()
    assert "private-data" not in safe_error(RuntimeError("private-data"))


def test_sdk_configuration():
    types.HttpOptions(timeout=45000, retry_options=types.HttpRetryOptions(attempts=1))
    types.GenerateContentConfig(response_mime_type="application/json", response_json_schema=SCHEMA)
    types.EmbedContentConfig(output_dimensionality=768)
    assert types.Content(parts=[types.Part.from_text(text=docs[0].page_content)]).parts


def test_follow_up_resolution():
    old = [{"question": "Atlas budget", "answer": "48,000"}]
    assert "Atlas" in search_query("Who leads it?", old)
    assert "Atlas" not in search_query("What is the loan period for Beacon?", old)
    assert "Atlas" not in search_query("solar panels", old)


def test_failing_index_can_resume():
    index = Index()
    try:

        def fail(_):
            raise UserError("Unavailable")

        with pytest.raises(UserError):
            index.sync(docs, fail)
        assert index.collection.count() == 0 and not index.ids
    finally:
        index.close()
