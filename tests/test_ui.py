from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_session_widgets():
    app = Path(__file__).parents[1] / "app.py"
    ui = AppTest.from_file(str(app), default_timeout=30).run()
    assert not ui.exception
    ui.button(key="samples").click().run()
    assert not ui.exception
    ws = ui.session_state["workspace"]
    assert len(ws.files) == 2
    if ui.toggle:
        ui.toggle[0].set_value(False).run()
    ui.chat_input[0].set_value("loan period").run()
    assert not ui.exception
    old = ws.chat
    assert old.turns[0].units[0].source.file == "Beacon.pdf"
    ui.button(key="new").click().run()
    assert not ws.chat.turns
    ui.button(key="history_" + old.id).click().run()
    assert ws.chat is old
    ui.button(key="remove_" + next(iter(ws.files))).click().run()
    assert not ui.exception
    assert len(ws.files) == 1 and not ws.chat.turns


def test_optional_access_code(monkeypatch):
    import secrets

    # Exercise the gate without making any provider requests.
    code = secrets.token_urlsafe(32)
    monkeypatch.setenv("EDITH_ACCESS_CODE", code)
    monkeypatch.setenv("GEMINI_API_KEY", secrets.token_urlsafe(32))
    app = Path(__file__).parents[1] / "app.py"
    ui = AppTest.from_file(str(app), default_timeout=30).run()
    assert not ui.toggle
    ui.text_input[0].set_value("incorrect").run()
    assert not ui.toggle and not ui.session_state["authorized"]
    ui.text_input[0].set_value(code).run()
    assert ui.toggle[0].value and ui.session_state["authorized"]
    other = AppTest.from_file(str(app), default_timeout=30).run()
    assert not other.toggle and not other.exception
