#!/usr/bin/env python3
"""Pre-generate crisp, kid-friendly MP3 voice clips for Lookie Cubes using edge-tts.

Generates 124 clips into audio/ (repo root, ready for Cloudflare Pages):
  - num_1.mp3 .. num_100.mp3 (strictly lowercase plain spoken words)
  - mode_1.mp3, mode_2.mp3, mode_3.mp3, mode_4.mp3, mode_5.mp3, mode_10.mp3
  - shape_3.mp3 .. shape_10.mp3 ("triangle" .. "decagon", strictly lowercase)
  - zone_fused.mp3 ("Magnetic rod ready!")
  - smash.mp3      ("Smash!")
  - chop.mp3       ("Chop!")
  - and.mp3        ("and")
  - equal_yes.mp3  ("Equal! Both sides are the same!")
  - left_more.mp3  ("Not equal! Left side has more!")
  - right_more.mp3 ("Not equal! Right side has more!")
  - party_10.mp3   ("Awesome ten! Dance party!")
  - party_100.mp3  ("One hundred! Mega dance party!")
  - peel.mp3       ("Let's count back down!")

Usage:
    python scripts/generate_audio.py
    python scripts/generate_audio.py --voice en-AU-WilliamMultilingualNeural --force
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

import edge_tts

DEFAULT_VOICE = "en-US-AnaNeural"
DEFAULT_OUT_DIR = Path(__file__).resolve().parent.parent / "audio"
CONCURRENCY = 4
MAX_RETRIES = 3

ONES = [
    "",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]

TENS = [
    "",
    "",
    "twenty",
    "thirty",
    "forty",
    "fifty",
    "sixty",
    "seventy",
    "eighty",
    "ninety",
]


def number_to_words(n: int) -> str:
    """Return strictly lowercase plain spoken words for integers 1..100."""
    if not 1 <= n <= 100:
        raise ValueError(f"Expected number in range 1..100, got {n}")
    if n < 20:
        return ONES[n]
    if n < 100:
        tens_word = TENS[n // 10]
        ones_word = ONES[n % 10]
        return f"{tens_word} {ones_word}" if ones_word else tens_word
    return "one hundred"


def build_manifest() -> list[tuple[str, str]]:
    """Build the ordered (filename, spoken_text) manifest of 124 audio clips."""
    clips: list[tuple[str, str]] = []

    for n in range(1, 101):
        clips.append((f"num_{n}.mp3", number_to_words(n)))

    mode_intros = {
        1: "Count by ones!",
        2: "Count by twos!",
        3: "Count by threes!",
        4: "Count by fours!",
        5: "Count by fives!",
        10: "Count by tens!",
    }
    for step, phrase in mode_intros.items():
        clips.append((f"mode_{step}.mp3", phrase))

    shapes = {
        3: "triangle",
        4: "square",
        5: "pentagon",
        6: "hexagon",
        7: "heptagon",
        8: "octagon",
        9: "nonagon",
        10: "decagon",
    }
    for sides, name in shapes.items():
        clips.append((f"shape_{sides}.mp3", name))

    clips.append(("zone_fused.mp3", "Magnetic rod ready!"))
    clips.append(("smash.mp3", "Smash!"))
    clips.append(("chop.mp3", "Chop!"))
    clips.append(("and.mp3", "and"))
    clips.append(("equal_yes.mp3", "Equal! Both sides are the same!"))
    clips.append(("left_more.mp3", "Not equal! Left side has more!"))
    clips.append(("right_more.mp3", "Not equal! Right side has more!"))
    clips.append(("party_10.mp3", "Awesome ten! Dance party!"))
    clips.append(("party_100.mp3", "One hundred! Mega dance party!"))
    clips.append(("peel.mp3", "Let's count back down!"))

    return clips


async def generate_clip(
    semaphore: asyncio.Semaphore,
    out_dir: Path,
    filename: str,
    text: str,
    voice: str,
    rate: str,
    pitch: str,
    force: bool,
    progress: dict[str, int],
    total: int,
) -> tuple[str, bool, str]:
    target = out_dir / filename
    tmp = out_dir / f"{filename}.tmp"

    if not force and target.exists() and target.stat().st_size > 1000:
        progress["done"] += 1
        return filename, True, f"skipped ({target.stat().st_size} B)"

    async with semaphore:
        last_error = ""
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                if tmp.exists():
                    tmp.unlink()
                communicate = edge_tts.Communicate(
                    text=text,
                    voice=voice,
                    rate=rate,
                    pitch=pitch,
                )
                await communicate.save(str(tmp))
                size = tmp.stat().st_size if tmp.exists() else 0
                if size <= 1000:
                    raise RuntimeError(f"Generated audio unexpectedly small ({size} B)")
                tmp.replace(target)
                progress["done"] += 1
                print(
                    f"[{progress['done']:3d}/{total}] {filename:<14} <- {text!r} ({size:,} B)",
                    flush=True,
                )
                return filename, True, f"generated ({size} B)"
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)
                if tmp.exists():
                    try:
                        tmp.unlink()
                    except OSError:
                        pass
                if attempt < MAX_RETRIES:
                    backoff = 2 ** (attempt - 1)
                    print(
                        f"  [retry {attempt}/{MAX_RETRIES - 1}] {filename}: {last_error} "
                        f"(waiting {backoff}s)",
                        flush=True,
                    )
                    await asyncio.sleep(backoff)

        progress["done"] += 1
        print(f"[{progress['done']:3d}/{total}] FAILED {filename}: {last_error}", flush=True)
        return filename, False, last_error


async def run_pipeline(args: argparse.Namespace) -> int:
    out_dir: Path = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = build_manifest()
    total = len(manifest)
    print(f"Generating {total} audio clips with voice={args.voice} -> {out_dir}")

    semaphore = asyncio.Semaphore(CONCURRENCY)
    progress = {"done": 0}

    tasks = [
        generate_clip(
            semaphore=semaphore,
            out_dir=out_dir,
            filename=filename,
            text=text,
            voice=args.voice,
            rate=args.rate,
            pitch=args.pitch,
            force=args.force,
            progress=progress,
            total=total,
        )
        for filename, text in manifest
    ]
    results = await asyncio.gather(*tasks)

    failures = [(name, info) for name, ok, info in results if not ok]
    valid_count = 0
    for filename, _ in manifest:
        path = out_dir / filename
        if path.exists() and path.stat().st_size > 1000:
            valid_count += 1

    print(f"\nVerified {valid_count}/{total} MP3 clips in {out_dir}")
    if failures:
        print("Failures:", flush=True)
        for name, info in failures:
            print(f"  - {name}: {info}", flush=True)
        return 1
    if valid_count != total:
        print(f"ERROR: Expected {total} valid clips (>1000 B), found {valid_count}")
        return 1
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate Lookie Cubes MP3 voice clips using edge-tts."
    )
    parser.add_argument(
        "--voice",
        default=DEFAULT_VOICE,
        help=f"edge-tts voice name (default: {DEFAULT_VOICE})",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help=f"Output directory for MP3 clips (default: {DEFAULT_OUT_DIR})",
    )
    parser.add_argument(
        "--rate",
        default="+5%",
        help="Speech rate adjustment (default: +5%%)",
    )
    parser.add_argument(
        "--pitch",
        default="+2Hz",
        help="Speech pitch adjustment (default: +2Hz)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Regenerate clips even if valid MP3 files already exist.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    return asyncio.run(run_pipeline(args))


if __name__ == "__main__":
    sys.exit(main())
