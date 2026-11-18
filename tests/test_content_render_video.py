from __future__ import annotations

import importlib.util
import json
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "jarvis-content"
    / "projects"
    / "pluie_poissons_yoro"
    / "render_video.py"
)
SPEC = importlib.util.spec_from_file_location("yoro_render_video", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
render_video = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(render_video)


def valid_timeline() -> dict:
    scenes = []
    for index in range(1, 7):
        start = (index - 1) * 1.0
        scenes.append({
            "index": index,
            "start_s": start,
            "end_s": start + 1.0,
            "duration_s": 1.0,
            "media": f"assets/images/scene_{index:02d}.png",
        })
    return {
        "format": {"width": 1080, "height": 1920, "fps": 30},
        "approval_required": True,
        "duration_s": 6.0,
        "timeline": scenes,
    }


def test_seconds_from_srt_parses_milliseconds():
    assert render_video.seconds_from_srt("00:01:02,500") == 62.5


def test_seconds_from_srt_rejects_invalid_timestamp():
    try:
        render_video.seconds_from_srt("1:2:3.500")
    except ValueError:
        pass
    else:
        raise AssertionError("Un horodatage SRT invalide doit être refusé.")


def test_valid_timeline_passes():
    assert render_video.validate_timeline(valid_timeline()) == []


def test_timeline_rejects_gap_between_scenes():
    data = valid_timeline()
    data["timeline"][2]["start_s"] = 2.5
    assert any("rupture ou chevauchement" in error for error in render_video.validate_timeline(data))


def test_timeline_rejects_empty_media_path():
    data = valid_timeline()
    data["timeline"][0]["media"] = ""
    assert any("chemin média manquant" in error for error in render_video.validate_timeline(data))


def test_timeline_rejects_path_traversal():
    for unsafe_path in ("../secret.png", "C:/secret.png"):
        data = valid_timeline()
        data["timeline"][0]["media"] = unsafe_path
        assert any("chemin média non sûr" in error for error in render_video.validate_timeline(data))


def test_timeline_rejects_duplicate_visuals():
    data = valid_timeline()
    data["timeline"][1]["media"] = data["timeline"][0]["media"]
    assert any("déjà utilisé" in error for error in render_video.validate_timeline(data))


def test_timeline_requires_manual_approval():
    data = valid_timeline()
    data["approval_required"] = False
    assert any("validation humaine" in error for error in render_video.validate_timeline(data))


def test_srt_rejects_overlapping_cues(tmp_path):
    subtitles = tmp_path / "overlap.srt"
    subtitles.write_text(
        "1\n00:00:00,000 --> 00:00:02,000\nPremier\n\n"
        "2\n00:00:01,500 --> 00:00:03,000\nDeuxième\n",
        encoding="utf-8",
    )
    errors = render_video.validate_srt(subtitles, 4.0)
    assert any("chevauchement" in error for error in errors)


def test_srt_rejects_cue_after_video_end(tmp_path):
    subtitles = tmp_path / "late.srt"
    subtitles.write_text(
        "1\n00:00:03,000 --> 00:00:05,000\nTrop tard\n",
        encoding="utf-8",
    )
    errors = render_video.validate_srt(subtitles, 4.0)
    assert any("dépasse la durée vidéo" in error for error in errors)



def test_yoro_project_files_pass_validation():
    project = SCRIPT.parent
    timeline = json.loads((project / "timeline.json").read_text(encoding="utf-8"))
    assert render_video.validate_timeline(timeline) == []
    assert render_video.validate_srt(project / "subtitles.srt", timeline["duration_s"]) == []


def test_hillier_project_files_pass_validation():
    project = SCRIPT.parents[1] / "lac_hillier"
    timeline = json.loads((project / "timeline.json").read_text(encoding="utf-8"))
    assert render_video.validate_timeline(timeline) == []
    assert render_video.validate_srt(project / "subtitles.srt", timeline["duration_s"]) == []
