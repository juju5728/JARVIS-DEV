import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from jarvis_video_renderer import (
    find_ffmpeg, load_manifest, resolve_asset, scene_filter,
)


class VideoRendererTests(unittest.TestCase):
    def test_load_manifest_rejects_empty_timeline(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "timeline.json"
            path.write_text(json.dumps({"timeline": []}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "aucune scène"):
                load_manifest(path)

    def test_load_manifest_requires_image_and_positive_duration(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "timeline.json"
            path.write_text(json.dumps({"timeline": [
                {"duration_s": 5, "media": ""}
            ]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Image manquante"):
                load_manifest(path)
            path.write_text(json.dumps({"timeline": [
                {"duration_s": 0, "media": "image.png"}
            ]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Durée invalide"):
                load_manifest(path)

    def test_resolve_asset_blocks_paths_outside_project(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "project"
            root.mkdir()
            outside = Path(temp) / "outside.png"
            outside.write_bytes(b"image")
            with self.assertRaisesRegex(ValueError, "rester dans le dossier"):
                resolve_asset(root, "../outside.png")

    def test_scene_filter_uses_vertical_output_and_expected_frames(self):
        value = scene_filter(5)
        self.assertIn("1080x1920", value)
        self.assertIn("d=150", value)
        self.assertIn("fps=30", value)

    def test_ffmpeg_explicit_missing_path_fails_clearly(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(FileNotFoundError, "FFmpeg introuvable"):
                find_ffmpeg(str(Path(temp) / "absent-ffmpeg.exe"))


if __name__ == "__main__":
    unittest.main()
