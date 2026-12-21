"""All user state belongs to a single Streamlit session."""

import re
from dataclasses import dataclass, field
from hashlib import sha256
from uuid import uuid4

from .documents import MAX_CHUNKS, MAX_FILES, PDF, UserError, extract
from .gemini import Budget, Passage, Unit, compact
from .search import Index, keyword_search, retrieve


@dataclass
class Turn:
    question: str
    units: list[Unit]
    ai: bool
    sampled: bool = False


@dataclass
class Chat:
    id: str = field(default_factory=lambda: uuid4().hex)
    turns: list[Turn] = field(default_factory=list)
    scope: str | None = None

    @property
    def title(self):
        return self.turns[0].question[:44] if self.turns else "New conversation"


def search_query(question, history):
    if history and (
        re.match(r"^(and|also|why|how much|what else)\b", question, re.IGNORECASE)
        or re.search(
            r"\b(it|its|this|these|that|those|them|they|their|she|he|his|her|more|again)\b",
            question,
            re.IGNORECASE,
        )
    ):
        previous = history[-1]
        return (
            question
            + "\nPrevious topic: "
            + previous["question"][:300]
            + " "
            + previous["answer"][:160]
        )
    return question


class Workspace:
    def __init__(self):
        self.files: dict[str, PDF] = {}
        self.budget = Budget()
        self.index = None
        self.embedding = None
        self.reset_chats()

    def reset_chats(self):
        self.chat = Chat()
        self.chats = [self.chat]

    def new_chat(self, scope=None):
        self.chats = [c for c in self.chats if c.turns][:19]
        self.chat = Chat(scope=scope)
        self.chats.insert(0, self.chat)

    def delete_chat(self):
        self.chats.remove(self.chat)
        if self.chats:
            self.chat = self.chats[0]
        else:
            self.reset_chats()

    def add(self, name, data):
        if any(p.name.casefold() == name.casefold() for p in self.files.values()):
            raise UserError(
                "That filename is already in your library. Remove it or rename the new file."
            )
        if len(self.files) >= MAX_FILES:
            raise UserError(f"Limit of {MAX_FILES} PDFs reached. Remove a document first.")
        if sha256(data).hexdigest() in self.files:
            raise UserError("This PDF is already in your library under another name.")
        pdf = extract(name, data)
        if sum(len(f.chunks) for f in self.files.values()) + len(pdf.chunks) > MAX_CHUNKS:
            raise UserError(
                "The library can hold 180 passages. Remove a PDF or use a smaller file."
            )
        self.files[pdf.id] = pdf
        return pdf

    def clear_index(self):
        if self.index is not None:
            self.index.close()
            self.index = None

    def remove(self, digest):
        self.clear_index()
        del self.files[digest]
        # Prior turns may paraphrase a removed document even without a citation.
        self.reset_chats()

    def chunks(self):
        return [
            d
            for p in self.files.values()
            if not self.chat.scope or p.id == self.chat.scope
            for d in p.chunks
        ]

    def ask(self, question, ai=None):
        """Stream validated units and commit a turn only after a complete response."""
        question = question.strip()
        if not 1 <= len(question) <= 1200:
            raise UserError("Enter a question of up to 1,200 characters.")
        chunks = self.chunks()
        if not chunks:
            raise UserError("Add a PDF or load the samples first.")
        history = [
            {
                "question": t.question,
                "answer": " ".join(u.text or u.source.quote for u in t.units)[:850],
            }
            for t in self.chat.turns[-4:]
            if t.units
        ]
        query = search_query(question, history)
        turn = Turn(question, [], ai is not None)
        if ai is None:
            matches = keyword_search(question, chunks)
            if query != question and not matches:
                matches = keyword_search(query, chunks)
            stream = (
                Unit("", Passage(d.metadata["source"], d.metadata["page"], compact(d.page_content)))
                for d in matches[:5]
            )
        else:
            if not self.index or self.embedding != ai.embedding:
                self.clear_index()
                self.index = Index()
                self.embedding = ai.embedding
            broad = bool(
                re.search(
                    r"\b(summar\w*|overview|study notes|interview|key (points|ideas|concepts)|main ideas)\b",
                    question,
                    re.IGNORECASE,
                )
            )
            docs = retrieve(self.index, chunks, query, ai.embed, broad)
            turn.sampled = broad and len(docs) < len(chunks)
            stream = ai.answer(question, history, docs)
        for unit in stream:
            turn.units.append(unit)
            yield unit
        self.chat.turns.append(turn)
        del self.chat.turns[:-30]
