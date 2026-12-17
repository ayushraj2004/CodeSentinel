from typer.testing import CliRunner

from codesentinel import __version__
from codesentinel.cli import app
from codesentinel.health import ComponentStatus, HealthReport

runner = CliRunner()


def test_version_flag():
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert __version__ in result.output


def test_doctor_succeeds_when_everything_is_ready(monkeypatch):
    component = ComponentStatus(name="qdrant", ok=True, detail="up")
    report = HealthReport(ok=True, components=[component])
    monkeypatch.setattr("codesentinel.cli.run_all_checks", lambda settings: report)
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 0
    assert "OK" in result.output


def test_doctor_exits_with_code_1_when_something_is_wrong(monkeypatch):
    component = ComponentStatus(name="qdrant", ok=False, detail="down")
    report = HealthReport(ok=False, components=[component])
    monkeypatch.setattr("codesentinel.cli.run_all_checks", lambda settings: report)
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 1
    assert "FAIL" in result.output


def test_config_lists_settings():
    result = runner.invoke(app, ["config"])
    assert result.exit_code == 0
    assert "llm_model" in result.output
