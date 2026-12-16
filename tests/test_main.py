from runeroute.config import Settings
from runeroute.generators.claude import ClaudeQuestGenerator
from runeroute.generators.template import TemplateQuestGenerator
from runeroute.main import build_generator


def test_default_settings_use_template_generator():
    assert isinstance(build_generator(Settings()), TemplateQuestGenerator)


def test_claude_setting_uses_claude_generator():
    assert isinstance(build_generator(Settings(generator="claude")), ClaudeQuestGenerator)


def test_legacy_llm_value_maps_to_claude(monkeypatch):
    monkeypatch.setenv("RUNEROUTE_GENERATOR", "llm")
    assert Settings.from_env().generator == "claude"


def test_settings_from_env_falls_back_on_bad_values(monkeypatch):
    monkeypatch.setenv("RUNEROUTE_GENERATOR", "gpt")
    monkeypatch.setenv("RUNEROUTE_HISTORY_CAPACITY", "lots")
    settings = Settings.from_env()
    assert settings.generator == "template"
    assert settings.history_capacity == 100


def test_settings_from_env_clamps_capacity(monkeypatch):
    monkeypatch.setenv("RUNEROUTE_HISTORY_CAPACITY", "1")
    assert Settings.from_env().history_capacity == 5


def test_settings_from_env_reads_values(monkeypatch):
    monkeypatch.setenv("RUNEROUTE_GENERATOR", " LLM ")
    monkeypatch.setenv("RUNEROUTE_LLM_MODEL", "claude-haiku-5-5")
    monkeypatch.setenv("RUNEROUTE_HISTORY_CAPACITY", "20")
    assert Settings.from_env() == Settings(generator="claude", llm_model="claude-haiku-5-5", history_capacity=20)
