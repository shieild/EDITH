from pathlib import Path

import pymupdf
import pytest

from edith.documents import MAX_BYTES, UserError, extract
from edith.workspace import Workspace

SAMPLES = Path(__file__).parents[1] / "samples"
ATLAS = (SAMPLES / "Atlas.pdf").read_bytes()
BEACON = (SAMPLES / "Beacon.pdf").read_bytes()


def make_pdf(pages=1, password=None):
    with pymupdf.open() as pdf:
        for _ in range(pages):
            pdf.new_page()
        if password:
            return pdf.tobytes(
                encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw=password, user_pw=password
            )
        return pdf.tobytes()


def test_pages_and_provenance():
    file = extract("Atlas.pdf", ATLAS)
    assert file.pages == 3
    assert [c.metadata["page"] for c in file.chunks] == [1, 2, 3]
    assert "48,000" in file.chunks[1].page_content
    assert all(c.metadata["source"] == file.name for c in file.chunks)


def test_chunking_keeps_page_boundaries():
    with pymupdf.open() as pdf:
        pdf.new_page()
        for page in ["sapphire", "emerald"]:
            target = pdf.new_page()
            for i in range(50):
                target.insert_text((20, 24 + 14 * i), (page + " ") * 8, fontsize=8)
        result = extract("dense.PDF", pdf.tobytes())
    assert result.skipped == 1 and len(result.chunks) > 2
    for doc in result.chunks:
        assert len(doc.page_content) <= 1400
        assert ("sapphire" in doc.page_content) == (doc.metadata["page"] == 2)
        assert ("emerald" in doc.page_content) == (doc.metadata["page"] == 3)


@pytest.mark.parametrize(
    "name, data",
    [
        ("empty.pdf", b""),
        ("fake.pdf", b"plaintext"),
        ("file.exe", ATLAS),
        ("../outside.pdf", ATLAS),
        ("broken.pdf", b"%PDF-123"),
        ("huge.pdf", b"%PDF-" + bytes(MAX_BYTES)),
        ("blank.pdf", make_pdf()),
        ("locked.pdf", make_pdf(password="test")),
        ("long.pdf", make_pdf(101)),
        ("bad\u202e.pdf", ATLAS),
    ],
    ids=[
        "empty",
        "header",
        "extension",
        "traversal",
        "corrupt",
        "size",
        "blank",
        "locked",
        "pages",
        "unicode",
    ],
)
def test_rejections(name, data):
    with pytest.raises(UserError):
        extract(name, data)


def library():
    ws = Workspace()
    ws.add("Atlas.pdf", ATLAS)
    ws.add("Beacon.pdf", BEACON)
    return ws


def test_duplicates():
    ws = library()
    with pytest.raises(UserError):
        ws.add("atlas.PDF", BEACON)
    with pytest.raises(UserError):
        ws.add("other.pdf", ATLAS)
    assert len(ws.files) == 2


def test_chat_scope_and_delete():
    ws = library()
    first = ws.chat
    units = list(ws.ask("loan period"))
    answer = units[0].source
    assert (answer.file, answer.page) == ("Beacon.pdf", 2) and "21 days" in answer.quote
    ws.new_chat(next(iter(ws.files)))
    assert not list(ws.ask("renew"))
    assert len(first.turns) == 1
    ws.delete_chat()
    assert ws.chat is first
    ws.remove(next(iter(ws.files)))
    assert not ws.chat.turns and len(ws.chats) == len(ws.files) == 1
    assert not list(ws.ask("moisture"))


def test_sessions_and_followup():
    a, b = library(), Workspace()
    list(a.ask("pilot budget"))
    followup = list(a.ask("And how much?"))
    assert followup[0].source.page == 2
    assert not b.files and not b.chat.turns and a.budget is not b.budget
    with pytest.raises(UserError):
        list(b.ask("pilot budget"))
    with pytest.raises(UserError):
        list(a.ask("a" * 1201))
    assert not list(a.ask("unmentionedword"))


def test_history_bounds_and_cancel():
    ws = library()
    stream = ws.ask("moisture")
    next(stream)
    stream.close()
    assert not ws.chat.turns
    for _ in range(31):
        list(ws.ask("battery"))
    assert len(ws.chat.turns) == 30
    for _ in range(21):
        ws.new_chat()
        list(ws.ask("loan"))
    assert len(ws.chats) == 20
