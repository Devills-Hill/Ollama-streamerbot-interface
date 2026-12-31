"""Focused contract tests for the native quick chat-command workflow."""
from pathlib import Path


def test_new_chat_command_trigger_starts_with_a_single_command_field():
    source = (Path(__file__).resolve().parents[1] / "web/assets/js/app.js").read_text(encoding="utf-8")
    assert 'type==="chat.command"?{command:"!command",case_sensitive:false}:{}' in source
    assert 'field("Command token (for example !hello or ?hello)","command")' in source


def test_chat_command_advanced_filters_are_hidden_by_default():
    source = (Path(__file__).resolve().parents[1] / "web/assets/js/app.js").read_text(encoding="utf-8")
    assert 'const advanced=make("details")' in source
    assert 'make("summary","Advanced options")' in source
    assert 'fieldTarget=advanced' in source
