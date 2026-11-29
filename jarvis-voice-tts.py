"""Moteur vocal JARVIS basé sur Edge TTS.
Lit la configuration enregistrée depuis le Hub et génère un MP3.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "jarvis-content" / "voice-config.json"
OUTPUT_DIR = ROOT / "jarvis-content" / "audio"
TEST_TEXT = (
    "Incroyable mais vrai ! Le wombat est un animal étonnant. "
    "Et le plus surprenant, c'est que ses crottes ont une forme cubique. "
    "Mais comment la nature arrive-t-elle à produire une telle forme ?"
)


def load_config() -> dict:
    defaults = {
        "provider": "edge-tts",
        "voice": "fr-FR-DeniseNeural",
        "rate": "+0%",
        "volume": "+0%",
        "pitch": "+0%",
    }
    if CONFIG.exists():
        defaults.update(json.loads(CONFIG.read_text(encoding="utf-8")))
    return defaults


async def synthesize(text: str, output: Path) -> None:
    try:
        import edge_tts
    except ImportError as exc:
        raise SystemExit(
            "edge-tts manquant. Installe-le avec : "
            "py -m pip install -r requirements-voice.txt"
        ) from exc

    config = load_config()
    communicate = edge_tts.Communicate(
        text=text,
        voice=config["voice"],
        rate=config.get("rate", "+0%"),
        volume=config.get("volume", "+0%"),
        pitch=config.get("pitch", "+0%"),
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    await communicate.save(str(output))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--text", default="")
    parser.add_argument("--output", default="")
    args = parser.parse_args()

    text = TEST_TEXT if args.test else args.text
    if not text.strip():
        parser.error("Indique --text ou utilise --test.")

    output = Path(args.output) if args.output else (
        OUTPUT_DIR / ("essai_voix_jarvis.mp3" if args.test else "narration.mp3")
    )
    if not output.is_absolute():
        output = ROOT / output

    asyncio.run(synthesize(text, output))
    print(f"Audio généré : {output}")
    if args.test and os.name == "nt":
        os.startfile(str(output))


if __name__ == "__main__":
    main()
