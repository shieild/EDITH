"""Opt-in, real provider smoke test with synthetic public sample documents."""

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv

from edith.gemini import Gemini
from edith.workspace import Workspace


@pytest.mark.skipif(
    os.getenv("EDITH_RUN_LIVE") != "1", reason="Live Gemini calls require explicit opt-in"
)
def test_live_gemini():
    root = Path(__file__).parents[1]
    load_dotenv(root / ".env")
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not key:
        import streamlit as st

        key = st.secrets["GEMINI_API_KEY"]
    ws = Workspace()
    for name in ["Atlas.pdf", "Beacon.pdf"]:
        ws.add(name, (root / "samples" / name).read_bytes())
    api = Gemini(
        key,
        os.getenv("EDITH_CHAT_MODEL", "gemini-3.5-flash-lite"),
        os.getenv("EDITH_EMBED_MODEL", "gemini-embedding-2"),
        ws.budget,
    )
    try:
        first = list(ws.ask("What is the Atlas pilot budget?", api))
        assert any(
            u.source.file == "Atlas.pdf" and u.source.page == 2 and "48,000" in u.source.quote
            for u in first
        )
        second = list(ws.ask("Who leads it?", api))
        assert any("Mira Shah" in u.source.quote for u in second)
        assert not list(ws.ask("What is the capital of Peru?", api))
    finally:
        api.client.close()
        ws.clear_index()
