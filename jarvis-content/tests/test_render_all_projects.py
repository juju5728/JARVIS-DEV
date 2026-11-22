"""Tests for the JARVIS Content batch renderer."""
from pathlib import Path
import sys

TOOLS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS_DIR))

from render_all_projects import build_command, discover_projects  # noqa: E402


def test_discover_projects_only_returns_folders_with_timelines(tmp_path: Path) -> None:
    projects = tmp_path / "projects"
    projects.mkdir()
    (projects / "z_project").mkdir()
    (projects / "a_project").mkdir()
    (projects / "a_project" / "timeline.json").write_text("{}", encoding="utf-8")
    (projects / "z_project" / "timeline.json").write_text("{}", encoding="utf-8")
    (projects / "unfinished").mkdir()

    found = discover_projects(projects)

    assert [project.name for project in found] == ["a_project", "z_project"]


def test_batch_command_forwards_voice_ffmpeg_and_check_options(tmp_path: Path) -> None:
    renderer = tmp_path / "render_video.py"
    project = tmp_path / "lac_hillier"

    command = build_command(
        renderer,
        project,
        ffmpeg=r"C:\\tools\\ffmpeg.exe",
        generate_voice=True,
        check_only=True,
    )

    assert command[1] == str(renderer)
    assert command[command.index("--project") + 1] == str(project)
    assert command[command.index("--ffmpeg") + 1] == r"C:\\tools\\ffmpeg.exe"
    assert "--generate-voice" in command
    assert "--check-only" in command


def test_discover_projects_rejects_missing_directory(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist"

    try:
        discover_projects(missing)
    except FileNotFoundError as exc:
        assert "Dossier projets introuvable" in str(exc)
    else:
        raise AssertionError("Une erreur était attendue pour un dossier absent.")
