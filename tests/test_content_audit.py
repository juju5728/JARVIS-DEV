from __future__ import annotations

import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "jarvis-content" / "audit_projects.py"
SPEC = importlib.util.spec_from_file_location("audit_projects", SCRIPT)
assert SPEC and SPEC.loader
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def make_project(root: Path, name: str = "demo") -> Path:
    project = root / name
    images = project / "assets" / "images"
    images.mkdir(parents=True)
    scenes = []
    for index in range(1, 7):
        image = f"assets/images/scene_{index}.png"
        (project / image).write_bytes(b"image")
        start = (index - 1) * 1.0
        scenes.append({
            "index": index,
            "start_s": start,
            "end_s": start + 1,
            "duration_s": 1,
            "media": image,
        })
    (project / "assets" / "narration.mp3").write_bytes(b"audio")
    (project / "render_video.py").write_text("# moteur de test", encoding="utf-8")
    (project / "narration.txt").write_text("Narration de test", encoding="utf-8")
    (project / "subtitles.srt").write_text(
        "1\n00:00:00,000 --> 00:00:02,000\nPremière phrase\n\n"
        "2\n00:00:02,000 --> 00:00:06,000\nDeuxième phrase\n",
        encoding="utf-8",
    )
    (project / "timeline.json").write_text(json.dumps({
        "format": {"width": 1080, "height": 1920, "fps": 30},
        "approval_required": True,
        "duration_s": 6,
        "timeline": scenes,
    }), encoding="utf-8")
    return project


def test_ready_project_is_reported_ready_to_render(tmp_path):
    project = make_project(tmp_path)
    report = audit.audit_project(project)
    assert report["status"] == "READY_TO_RENDER"
    assert report["images_present"] == 6
    assert report["missing"] == []
    assert report["errors"] == []


def test_missing_images_and_audio_block_project(tmp_path):
    project = make_project(tmp_path)
    (project / "assets" / "images" / "scene_3.png").unlink()
    (project / "assets" / "narration.mp3").unlink()
    report = audit.audit_project(project)
    assert report["status"] == "BLOCKED"
    assert "assets/images/scene_3.png" in report["missing"]
    assert "assets/narration.mp3" in report["missing"]


def test_invalid_timeline_and_overlapping_subtitles_are_reported(tmp_path):
    project = make_project(tmp_path)
    data = json.loads((project / "timeline.json").read_text(encoding="utf-8"))
    data["timeline"][2]["start_s"] = 2.5
    data["timeline"][2]["media"] = "../outside.png"
    (project / "timeline.json").write_text(json.dumps(data), encoding="utf-8")
    (project / "subtitles.srt").write_text(
        "1\n00:00:00,000 --> 00:00:03,000\nUn\n\n"
        "2\n00:00:02,000 --> 00:00:04,000\nDeux\n",
        encoding="utf-8",
    )
    report = audit.audit_project(project)
    assert report["status"] == "BLOCKED"
    assert any("rupture" in error for error in report["errors"])
    assert any("non sûr" in error for error in report["errors"])
    assert any("chevauchement" in error for error in report["errors"])


def test_project_without_timeline_is_only_preparation(tmp_path):
    project = tmp_path / "poulpe"
    project.mkdir()
    (project / "script.txt").write_text("Script", encoding="utf-8")
    report = audit.audit_project(project)
    assert report["status"] == "PREPARATION"
    assert report["missing"] == ["timeline.json"]


def test_existing_final_mp4_is_reported_exported(tmp_path):
    project = make_project(tmp_path)
    output = project / "exports"
    output.mkdir()
    (output / "demo_final.mp4").write_bytes(b"mp4")
    report = audit.audit_project(project)
    assert report["status"] == "EXPORTED"


def test_audit_projects_skips_unrelated_directories(tmp_path):
    make_project(tmp_path)
    (tmp_path / "notes").mkdir()
    reports = audit.audit_projects(tmp_path)
    assert [item["project"] for item in reports] == ["demo"]


def test_empty_final_mp4_is_blocked(tmp_path):
    project = make_project(tmp_path)
    output = project / "exports"
    output.mkdir()
    (output / "demo_final.mp4").write_bytes(b"")
    report = audit.audit_project(project)
    assert report["status"] == "BLOCKED"
    assert any("MP4 exporté est vide" in error for error in report["errors"])


def test_boolean_timing_values_are_rejected(tmp_path):
    project = make_project(tmp_path)
    data = json.loads((project / "timeline.json").read_text(encoding="utf-8"))
    data["timeline"][0]["start_s"] = True
    (project / "timeline.json").write_text(json.dumps(data), encoding="utf-8")
    report = audit.audit_project(project)
    assert report["status"] == "BLOCKED"
    assert any("horaires/durée invalides" in error for error in report["errors"])


def test_missing_renderer_blocks_project(tmp_path):
    project = make_project(tmp_path)
    (project / "render_video.py").unlink()
    report = audit.audit_project(project)
    assert report["status"] == "BLOCKED"
    assert "render_video.py (moteur de rendu)" in report["missing"]


def test_strict_mode_detects_empty_projects_directory(tmp_path, monkeypatch):
    monkeypatch.setattr("sys.argv", ["audit_projects.py", "--strict", "--projects-dir", str(tmp_path)])
    assert audit.main() == 1
