from jarvis_video_v1 import Scene, VideoProject
import json

def test_timeline_is_sequential():
    project = VideoProject("Fruits")
    project.add_scene(Scene("Accroche", 5, "Voici cinq secrets"))
    project.add_scene(Scene("Banane", 11, "La banane est une baie"))
    timeline = project.timeline()
    assert timeline[0]["start_s"] == 0
    assert timeline[0]["end_s"] == 5
    assert timeline[1]["start_s"] == 5
    assert project.duration_s == 16

def test_manifest_requires_manual_approval(tmp_path):
    project = VideoProject("Test")
    project.add_scene(Scene("Une scène", 3.5, "Bonjour"))
    path = project.save_manifest(tmp_path / "video.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["format"]["aspect_ratio"] == "9:16"
    assert data["approval_required"] is True
    assert data["publication"] == "MANUAL_APPROVAL_ONLY"

def test_invalid_scene_is_rejected():
    try:
        Scene("", 0, "")
    except ValueError:
        pass
    else:
        raise AssertionError("Une scène invalide doit être refusée")
