from runeroute import main


def isolate(monkeypatch, *names):
    # load_dotenv writes straight to os.environ; setting then deleting through
    # monkeypatch makes it restore the original (absent) state after the test.
    for name in names:
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)


def test_build_app_loads_settings_from_dotenv_file(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("RUNEROUTE_GENERATOR=gemini\nRUNEROUTE_GEMINI_MODEL=gemini-from-dotenv\n")
    monkeypatch.chdir(tmp_path)
    isolate(monkeypatch, "RUNEROUTE_GENERATOR", "RUNEROUTE_GEMINI_MODEL")

    app = main.build_app()

    assert app.state.generator.source == "gemini"
    assert app.state.generator._model == "gemini-from-dotenv"


def test_real_environment_variables_override_dotenv(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("RUNEROUTE_GENERATOR=gemini\n")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RUNEROUTE_GENERATOR", "template")

    assert main.build_app().state.generator.source == "template"
