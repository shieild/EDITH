"""Streamlit entry point. No cached document data or shared chat history."""

import hmac
import os
import re
from html import escape
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from edith.art import BRAND, HERO
from edith.documents import MAX_FILES, UserError
from edith.gemini import Gemini, safe_error
from edith.workspace import Workspace

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
st.set_page_config(
    page_title="EDITH · Document assistant",
    page_icon=":material/layers:",
    layout="wide",
    initial_sidebar_state="auto",
)
st.html(f"<style>{(ROOT / 'edith/style.css').read_text(encoding='utf8')}</style>")


def setting(name, default=""):
    if value := os.getenv(name):
        return value.strip()
    try:
        return str(st.secrets.get(name, default)).strip()
    except FileNotFoundError:
        return default


key = setting("GEMINI_API_KEY") or setting("GOOGLE_API_KEY")
access_code = setting("EDITH_ACCESS_CODE")
model = setting("EDITH_CHAT_MODEL", "gemini-3.5-flash-lite")
embedding = setting("EDITH_EMBED_MODEL", "gemini-embedding-2")
state = st.session_state
if "workspace" not in state:
    state.workspace = Workspace()
    state.upload_id = 0
    state.notices = []
ws = state.workspace


def unlock():
    entered = state.pop("unlock_code", "")
    state.authorized = hmac.compare_digest(entered.encode(), access_code.encode())


locked = bool(key and access_code and not state.get("authorized"))

ACTIONS = [
    (
        "Summarize",
        "Get the key points",
        "subject",
        "Summarize the main ideas and key facts in the selected documents.",
    ),
    (
        "Explain",
        "Simplify concepts",
        "lightbulb",
        "Explain the key concepts in these documents in simple language.",
    ),
    (
        "Study notes",
        "Organize your notes",
        "edit_note",
        "Create concise study notes with definitions and key facts.",
    ),
    (
        "Interview prep",
        "Practice with Q&A",
        "forum",
        "Generate five interview questions and answers grounded in the documents.",
    ),
]


def ingest(items):
    with st.spinner("Reading PDF pages…"):
        for name, data in items:
            try:
                pdf = ws.add(name, data)
                if pdf.skipped:
                    state.notices.append(f"Skipped {pdf.skipped} pages without readable text.")
            except UserError as exc:
                state.notices.append(safe_error(exc))
    state.upload_id += 1
    st.rerun()


def new_chat():
    ws.new_chat()


def show_question(question):
    st.html(f'<div class="question">{escape(question)}</div>')


def display_unit(unit, number):
    src = unit.source
    label = f"{escape(src.file)} &nbsp; · &nbsp; p. {src.page}"
    if unit.text:
        st.html(f'<div class="claim">{escape(unit.text)} <span class="ref">[{number}]</span></div>')
        safe_name = re.sub(r"([^\w. -])", r"\\\1", src.file)
        with st.expander(
            f"[{number}] {safe_name} · Page {src.page}", icon=":material/format_quote:"
        ):
            st.html(
                f'<div class="source-label">{label}</div><div class="quote">{escape(src.quote)}</div>'
            )
    else:
        st.html(
            f'<div class="passage"><div class="source-label">{label}</div><div class="quote">{escape(src.quote)}</div></div>'
        )


def show_answer(turn):
    with st.chat_message("assistant", avatar=":material/layers:"):
        st.caption(
            "EDITH  ·  Gemini" if turn.ai else "EDITH  ·  Matching passages  ·  Local search"
        )
        if turn.sampled:
            st.caption("Based on a selection of passages across the library scope.")
        if not turn.units:
            st.write(
                "I couldn’t verify an answer from these PDFs."
                if turn.ai
                else "No matching passages. Try a term from the PDF or change the document selection."
            )
        for n, unit in enumerate(turn.units, 1):
            display_unit(unit, n)


with st.sidebar:
    st.html(BRAND)
    st.button(
        "New chat",
        icon=":material/add:",
        key="new",
        type="primary",
        width="stretch",
        on_click=new_chat,
    )
    st.html(f'<div class="section">Documents <span>{len(ws.files)} / {MAX_FILES}</span></div>')
    uploaded = st.file_uploader(
        "Upload PDFs",
        type=["pdf"],
        accept_multiple_files=True,
        key=f"uploads{state.upload_id}",
        label_visibility="collapsed",
    )
    if uploaded:
        if len(uploaded) > MAX_FILES:
            state.notices.append("Choose up to five files at a time.")
            state.upload_id += 1
            st.rerun()
        ingest((f.name, f.getvalue()) for f in uploaded)
    for message in state.notices:
        st.warning(message)
    state.notices.clear()
    if not ws.files and st.button(
        "Try sample PDFs", icon=":material/book_2:", key="samples", width="stretch"
    ):
        ingest(
            (name, (ROOT / "samples" / name).read_bytes()) for name in ("Atlas.pdf", "Beacon.pdf")
        )
    for item in list(ws.files.values()):
        with st.container(
            key="doc_" + item.id, horizontal=True, vertical_alignment="center", gap="small"
        ):
            st.html(
                f'<div class="filename" title="{escape(item.name)}">{escape(item.name)}<small>{item.pages} pages · {len(item.chunks)} passages</small></div>'
            )
            with st.popover("", icon=":material/more_horiz:", help="Document actions"):
                st.text(item.name)
                st.caption(
                    "Removal also clears all conversations to discard references to the file."
                )
                if st.button("Remove PDF", icon=":material/delete:", key="remove_" + item.id):
                    ws.remove(item.id)
                    st.rerun()
    st.html('<div class="section history">Conversations</div>')
    if not any(c.turns for c in ws.chats):
        st.html('<div class="empty">Your chats will appear here.</div>')
    for chat in ws.chats:
        if chat.turns:
            label = "".join(ch if ch.isalnum() or ch in " .,!?'’-" else " " for ch in chat.title)
            if st.button(
                label.strip() or "Conversation",
                key="history_" + chat.id,
                icon=":material/chat_bubble_outline:",
                type="secondary" if chat is ws.chat else "tertiary",
                width="stretch",
            ):
                ws.chat = chat
                st.rerun()
    with st.expander("Privacy & limits", icon=":material/shield:"):
        st.caption(
            "PDFs and chats are temporary for this browser session. Refreshing may clear them. No OCR. Limit of 5 PDFs, 10 MB and 100 pages each, 180 total passages."
        )
        st.caption(
            "With Gemini enabled, asking sends selected document text, filenames, questions and recent chat to Google. Free-tier data may be used to improve products. Avoid sensitive material."
        )
        st.caption(
            "Up to 16 API calls per minute and 120 per day per session. Server and provider limits also apply."
        )


with st.container(key="top", horizontal=True, vertical_alignment="center"):
    st.html(
        '<div class="crumb"><span>Workspace</span><b> / </b>' + escape(ws.chat.title) + "</div>"
    )
    with st.popover("Settings", icon=":material/tune:", key="settings"):
        st.markdown("**Answer mode**")
        if locked:
            st.text_input(
                "Gemini access code",
                type="password",
                key="unlock_code",
                on_change=unlock,
                max_chars=256,
            )
            if state.get("authorized") is False:
                st.caption("That code did not match.")
        elif key:
            st.toggle("Use Gemini", value=True, key="cloud")
            st.caption(f"{model} · {embedding}")
        else:
            st.caption(
                "Local search finds exact passages. To enable AI tools, the app owner can set GEMINI_API_KEY in Streamlit secrets or .env and restart."
            )
        st.caption("Local search runs on this app server without sending text to Gemini.")
        if ws.chat.turns and st.button("Delete conversation", icon=":material/delete:"):
            ws.delete_chat()
            st.rerun()
cloud = bool(key and not locked and state.get("cloud", True))

prompt = None
if ws.files:
    options = [None, *ws.files]
    if len(ws.files) > 1:
        choice = st.selectbox(
            "Search in",
            options,
            index=options.index(ws.chat.scope),
            format_func=lambda k: ws.files[k].name if k else "All documents",
            key="scope_" + ws.chat.id,
            label_visibility="collapsed",
            width=270,
        )
        if choice != ws.chat.scope:
            if ws.chat.turns:
                ws.new_chat(scope=choice)
            else:
                ws.chat.scope = choice
            st.rerun()

if not ws.chat.turns:
    title = "Ask your <em>documents</em>" if ws.files else "Chat with your <em>PDFs</em>"
    subtitle = (
        (
            "Choose a tool or ask a question about your documents."
            if cloud
            else "Search by keyword or phrase to find passages with page references."
        )
        if ws.files
        else "Upload a PDF to get answers, summaries, and study notes with sources."
    )
    mobile_tip = (
        '<div class="mobile-tip">Open the sidebar at the top left to add PDFs.</div>'
        if not ws.files
        else ""
    )
    st.html(f'<div class="hero">{HERO}<h1>{title}</h1><p>{subtitle}</p>{mobile_tip}</div>')
    tip = ""
    with st.container(key="actions", horizontal=True, gap="small"):
        for i, (name, hint, icon, instruction) in enumerate(ACTIONS):
            if st.button(
                f"**{name}**  \n{hint}",
                key=f"action{i}",
                icon=f":material/{icon}:",
                width="stretch",
            ):
                if not ws.files:
                    tip = "Add a PDF in the sidebar or try the sample files first."
                elif not cloud:
                    tip = "This tool needs Gemini. Open Settings for setup details or search the PDFs below."
                else:
                    prompt = instruction
    if tip:
        st.info(tip)
    if ws.files:
        selected = [ws.files[ws.chat.scope]] if ws.chat.scope else list(ws.files.values())
        with st.container(key="suggestions", horizontal=True, horizontal_alignment="center"):
            for item in selected[:2]:
                if item.name == "Atlas.pdf" and any(
                    "Atlas pilot budget" in d.page_content for d in item.chunks
                ):
                    suggestion = "What is the Atlas pilot budget?"
                elif item.name == "Beacon.pdf" and any(
                    "Beacon loan period" in d.page_content for d in item.chunks
                ):
                    suggestion = "What is the Beacon loan period?"
                else:
                    topic = " ".join(re.findall(r"[^\W_]+", item.chunks[0].page_content)[:6])[:54]
                    suggestion = f"What does the text say about {topic}?" if cloud else topic
                if suggestion and st.button(
                    suggestion, icon=":material/arrow_outward:", key="suggest_" + item.id
                ):
                    prompt = suggestion
else:
    for turn in ws.chat.turns:
        show_question(turn.question)
        show_answer(turn)

if query := st.chat_input(
    "Ask a question about your PDFs…" if cloud else "Search your PDFs…",
    max_chars=1200,
    key="question",
):
    prompt = query

if prompt:
    if not ws.files:
        st.info("Upload a PDF or choose Try sample PDFs in the sidebar to get started.")
    else:
        show_question(prompt)
        live = st.empty()
        api = None
        try:
            with (
                live.container(),
                st.chat_message("assistant", avatar=":material/layers:"),
                st.spinner("Finding evidence…" if cloud else "Searching pages…"),
            ):
                if cloud:
                    api = Gemini(key, model, embedding, ws.budget)
                for n, unit in enumerate(ws.ask(prompt, api), 1):
                    display_unit(unit, n)
        except Exception as exc:  # noqa: BLE001 - mask provider errors at the UI boundary
            live.empty()
            st.error(safe_error(exc))
        else:
            st.rerun()
        finally:
            if api is not None:
                api.client.close()

if cloud:
    notice = "Gemini enabled · Asking sends PDF text, filenames and chat to Google. Check sources."
elif locked:
    notice = "Local search · Enter your access code in Settings to use Gemini."
elif key:
    notice = "Local search · Gemini is off in Settings."
else:
    notice = "Local search · Add a Gemini key to enable AI tools."
st.html(f'<div class="notice">{notice}</div>')
