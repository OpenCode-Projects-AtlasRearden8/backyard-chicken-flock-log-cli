import subprocess
import sys
from pathlib import Path

from flocklog.cli import main


def _use_log(monkeypatch, tmp_path):
    log = tmp_path / "flock.json"
    monkeypatch.setenv("FLOCKLOG_FILE", str(log))
    return log


def test_init_refuses_overwrite_without_force(monkeypatch, tmp_path, capsys):
    log = _use_log(monkeypatch, tmp_path)
    assert main(["init"]) == 0
    assert log.exists()
    capsys.readouterr()
    assert main(["init"]) == 2
    assert "already exists" in capsys.readouterr().err
    assert main(["init", "--force"]) == 0


def test_full_workflow_stats_and_exports(monkeypatch, tmp_path, capsys):
    log = _use_log(monkeypatch, tmp_path)
    assert main(["init"]) == 0
    assert main(["hen", "add", "Nugget", "--hatch", "2025-04-01"]) == 0
    assert main(["feed", "add", "2026-06-01", "--kg", "10", "--cost", "20"]) == 0
    for offset in range(1, 6):
        assert (
            main(
                [
                    "log",
                    f"2026-06-0{offset}",
                    "--eggs",
                    "2",
                    "--feed-kg",
                    "1",
                    "--note",
                    "daily check",
                ]
            )
            == 0
        )
    capsys.readouterr()

    assert main(["stats"]) == 0
    output = capsys.readouterr().out
    assert "Eggs collected : 10" in output
    assert "Feed cost/egg  : $1.00" in output
    assert "Nugget" in output
    assert "Production trend" in output

    csv_path = tmp_path / "export.csv"
    assert main(["export", "--format", "csv", "--out", str(csv_path)]) == 0
    csv_text = csv_path.read_text(encoding="utf-8")
    assert csv_text.startswith("date,eggs,feed_kg")
    assert "2026-06-01,2,1" in csv_text

    md_path = tmp_path / "export.md"
    assert main(["export", "--format", "markdown", "--out", str(md_path)]) == 0
    md_text = md_path.read_text(encoding="utf-8")
    assert "# Backyard Chicken Flock Log" in md_text
    assert "**Feed cost per egg: $1.00**" in md_text


def test_hen_list_empty_message(monkeypatch, tmp_path, capsys):
    _use_log(monkeypatch, tmp_path)
    main(["init"])
    capsys.readouterr()
    assert main(["hen", "list"]) == 0
    assert "No hens recorded" in capsys.readouterr().out


def test_log_merges_same_day_and_validates(monkeypatch, tmp_path, capsys):
    _use_log(monkeypatch, tmp_path)
    main(["init"])
    assert main(["log", "2026-06-01", "--eggs", "4"]) == 0
    assert main(["log", "2026-06-01", "--molt", "--treatment", "Extra oyster shell"]) == 0
    capsys.readouterr()
    assert main(["stats"]) == 0
    output = capsys.readouterr().out
    assert "Eggs collected : 4" in output
    assert "Molt days      : 1" in output
    assert "Extra oyster shell" in output
    assert main(["log", "2026-06-02"]) == 2
    assert "at least one" in capsys.readouterr().err


def test_stats_rejects_bad_window(monkeypatch, tmp_path, capsys):
    _use_log(monkeypatch, tmp_path)
    main(["init"])
    capsys.readouterr()
    assert main(["stats", "--window", "0"]) == 2
    assert "at least 1" in capsys.readouterr().err


def test_missing_log_gives_actionable_error(monkeypatch, tmp_path, capsys):
    _use_log(monkeypatch, tmp_path)
    assert main(["stats"]) == 2
    assert "flocklog init" in capsys.readouterr().err


def test_module_entry_point_runs(monkeypatch, tmp_path):
    log = _use_log(monkeypatch, tmp_path)
    repo_root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-m", "flocklog", "init"],
        cwd=repo_root,
        env={
            "PATH": "/usr/bin:/bin",
            "FLOCKLOG_FILE": str(log),
            "PYTHONPATH": str(repo_root),
        },
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert log.exists()
    assert "Created flock log" in result.stdout
