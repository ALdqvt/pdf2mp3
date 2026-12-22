#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["piper-tts"]
# ///
"""Convert a PDF paper to an MP3 for listening.

Usage: ./pdf2mp3.py paper.pdf [more.pdf ...]
"""

import re
import subprocess
import sys
from pathlib import Path

VOICE = "en_GB-alba-medium"  # others: en_GB-jenny_dioco-medium, en_GB-cori-medium
VOICE_DIR = Path.home() / ".cache" / "piper-voices"
PAUSE_SECONDS = "0.4"


def ensure_voice() -> None:
    if (VOICE_DIR / f"{VOICE}.onnx").exists():
        return
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "piper.download_voices",
            VOICE,
            "--data-dir",
            str(VOICE_DIR),
        ],
        check=True,
    )


def extract_text(pdf: Path) -> str:
    # No -layout flag: it tends to interleave columns in two-column papers
    return subprocess.run(
        ["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=True
    ).stdout


def clean(text: str) -> str:
    text = re.split(r"\n\s*(References|REFERENCES|Bibliography)\s*\n", text)[0]
    text = re.sub(r"-\n(\w)", r"\1", text)  # re-join hyphenated words
    text = re.sub(r"\[\d+(?:[,–-]\s*\d+)*\]", "", text)  # drop citations like [3, 4]
    text = re.sub(r"\(\w+ et al\.,? \d{4}\)", "", text)  # drop (Smith et al., 2020)
    text = re.sub(r"https?://\S+", "", text)  # drop URLs
    text = re.sub(r"\n{2,}", "<PARA>", text)  # mark paragraph breaks
    text = re.sub(r"\s*\n\s*", " ", text)  # join wrapped lines
    paragraphs = [re.sub(r"\s+", " ", p).strip() for p in text.split("<PARA>")]
    # Piper treats each input line as one utterance, so one paragraph per line
    return "\n".join(p for p in paragraphs if p)


def convert(pdf: Path) -> None:
    text = clean(extract_text(pdf))
    wav, mp3 = pdf.with_suffix(".wav"), pdf.with_suffix(".mp3")

    subprocess.run(
        [
            sys.executable,
            "-m",
            "piper",
            "-m",
            VOICE,
            "--data-dir",
            str(VOICE_DIR),
            "--sentence-silence",
            PAUSE_SECONDS,
            "-f",
            str(wav),
        ],
        input=text,
        text=True,
        check=True,
    )
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-b:a", "64k", str(mp3)],
        check=True,
    )
    wav.unlink()
    print(f"Written {mp3}")


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ensure_voice()
    for arg in sys.argv[1:]:
        convert(Path(arg))


if __name__ == "__main__":
    main()
