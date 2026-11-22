"""Regression tests for the shared JARVIS Content renderer."""
from pathlib import Path
import sys

RENDERER_DIR = (
    Path(__file__).resolve().parents[1]
    / "projects"
    / "pluie_poissons_yoro"
)
sys.path.insert(0, str(RENDERER_DIR))

from render_video import default_output_path, main, validate_project_assets  # noqa: E402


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


def build_media_fixture(tmp_path: Path) -> tuple[Path, list[dict], Path]:
    project = tmp_path / "media_project"
    image_dir = project / "assets" / "images"
    image_dir.mkdir(parents=True)
    scenes = []
    for index in range(1, 7):
        filename = f"scene_{index}.png"
        (image_dir / filename).write_bytes(b"image-bytes")
        scenes.append({"media": f"assets/images/{filename}"})
    audio = project / "assets" / "narration.mp3"
    audio.write_bytes(b"audio-bytes")
    return project, scenes, audio


def test_non_empty_assets_pass_pre_render_validation(tmp_path: Path) -> None:
    project, scenes, audio = build_media_fixture(tmp_path)

    image_paths, errors = validate_project_assets(project, scenes, audio)

    assert len(image_paths) == 6
    assert errors == []


def test_zero_byte_image_is_rejected_before_ffmpeg(tmp_path: Path) -> None:
    project, scenes, audio = build_media_fixture(tmp_path)
    (project / scenes[2]["media"]).write_bytes(b"")

    image_paths, errors = validate_project_assets(project, scenes, audio)

    assert len(image_paths) == 5
    assert any("Visuel scène 3 vide" in error for error in errors)


def test_zero_byte_audio_is_rejected_before_ffmpeg(tmp_path: Path) -> None:
    project, scenes, audio = build_media_fixture(tmp_path)
    audio.write_bytes(b"")

    image_paths, errors = validate_project_assets(project, scenes, audio)

    assert len(image_paths) == 6
    assert any("Audio de narration vide" in error for error in errors)


def test_parent_directory_image_path_is_rejected(tmp_path: Path) -> None:
    project, scenes, audio = build_media_fixture(tmp_path)
    scenes[0]["media"] = "../outside.png"

    image_paths, errors = validate_project_assets(project, scenes, audio)

    assert len(image_paths) == 5
    assert any("chemin média non sûr" in error for error in errors)


def test_missing_image_is_reported_before_ffmpeg(tmp_path: Path) -> None:
    project, scenes, audio = build_media_fixture(tmp_path)
    (project / scenes[4]["media"]).unlink()

    image_paths, errors = validate_project_assets(project, scenes, audio)

    assert len(image_paths) == 5
    assert any("Visuel scène 5 manquant" in error for error in errors)



def test_invalid_timeline_json_returns_clean_error(tmp_path: Path, monkeypatch) -> None:
    project = tmp_path / "broken_project"
    project.mkdir()
    (project / "timeline.json").write_text("{invalid-json", encoding="utf-8")
    monkeypatch.setattr(
        sys, "argv",
        ["render_video.py", "--project", str(project), "--check-only"],
    )

    assert main() == 2
