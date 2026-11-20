"""Regression tests for the shared JARVIS Content renderer."""
from pathlib import Path
import sys

RENDERER_DIR = (
    Path(__file__).resolve().parents[1]
    / "projects"
    / "pluie_poissons_yoro"
)
sys.path.insert(0, str(RENDERER_DIR))

from render_video import default_output_path  # noqa: E402


def test_default_output_name_matches_project(tmp_path: Path) -> None:
    project = tmp_path / "lac_hillier"
    project.mkdir()

    assert default_output_path(project) == (
        project / "exports" / "lac_hillier_final.mp4"
    ).resolve()


def test_two_projects_do_not_share_default_output(tmp_path: Path) -> None:
    yoro = tmp_path / "pluie_poissons_yoro"
    hillier = tmp_path / "lac_hillier"
    yoro.mkdir()
    hillier.mkdir()

    assert default_output_path(yoro) != default_output_path(hillier)
    assert default_output_path(yoro).name == "pluie_poissons_yoro_final.mp4"
    assert default_output_path(hillier).name == "lac_hillier_final.mp4"


def test_explicit_output_path_is_preserved(tmp_path: Path) -> None:
    project = tmp_path / "lac_hillier"
    project.mkdir()
    custom = tmp_path / "exports" / "custom_cut.mp4"

    assert default_output_path(project, custom) == custom.resolve()
