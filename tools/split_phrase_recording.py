#!/usr/bin/env python3
"""Split one long phrase recording into MP3s named by the CSV ids.

The reader pauses between phrases. ffmpeg finds those pauses. When the number
of pieces matches the CSV, each piece is saved as <id>.mp3. A spoken "Number 1"
with its own pause is optional: twice as many pieces keeps the phrase and drops
the number. Any other count is a mismatch. Nothing is renamed onto the wrong id.

No text-to-speech. This only cuts a recording a person already made.
"""

from __future__ import annotations

import argparse
import csv
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

PHRASE_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SILENCE_START = re.compile(r"silence_start:\s*([0-9.]+)")
SILENCE_END = re.compile(r"silence_end:\s*([0-9.]+)")


@dataclass(frozen=True)
class Span:
    start: float
    end: float

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


@dataclass(frozen=True)
class Phrase:
    id: str
    papiamentu: str
    english: str


@dataclass(frozen=True)
class Plan:
    kind: str
    assigned: list[tuple[Phrase, Span]]
    unused: list[Span]
    notes: list[str]


def read_phrases(path: Path) -> list[Phrase]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    phrases: list[Phrase] = []
    seen: set[str] = set()
    for row in rows:
        phrase_id = (row.get("id") or "").strip()
        papiamentu = (row.get("papiamentu") or "").strip()
        english = (row.get("english") or "").strip()
        if not phrase_id or not papiamentu:
            raise SystemExit(f"{path}: a row is missing id or papiamentu")
        if not PHRASE_ID.fullmatch(phrase_id):
            raise SystemExit(f"{path}: id {phrase_id!r} cannot be a file name")
        if phrase_id in seen:
            raise SystemExit(f"{path}: id {phrase_id} is repeated")
        seen.add(phrase_id)
        phrases.append(Phrase(phrase_id, papiamentu, english))
    if not phrases:
        raise SystemExit(f"{path}: no phrases")
    return phrases


def parse_silences(log: str, duration: float) -> list[tuple[float, float]]:
    starts = [float(value) for value in SILENCE_START.findall(log)]
    ends = [float(value) for value in SILENCE_END.findall(log)]
    silences: list[tuple[float, float]] = []
    for index, start in enumerate(starts):
        end = ends[index] if index < len(ends) else duration
        start = min(max(0.0, start), duration)
        end = min(max(start, end), duration)
        if end > start:
            silences.append((start, end))
    return silences


def speech_regions(duration: float, silences: list[tuple[float, float]]) -> list[Span]:
    regions: list[Span] = []
    cursor = 0.0
    for start, end in silences:
        if start > cursor + 1e-4:
            regions.append(Span(cursor, start))
        cursor = max(cursor, end)
    if duration > cursor + 1e-4:
        regions.append(Span(cursor, duration))
    return regions


def pad_regions(regions: list[Span], duration: float, pad: float) -> list[Span]:
    padded: list[Span] = []
    for index, region in enumerate(regions):
        previous_end = 0.0 if index == 0 else regions[index - 1].end
        next_start = duration if index + 1 == len(regions) else regions[index + 1].start
        left = min(pad, max(0.0, (region.start - previous_end) / 2))
        right = min(pad, max(0.0, (next_start - region.end) / 2))
        padded.append(Span(max(0.0, region.start - left), min(duration, region.end + right)))
    return padded


def phrase_spans(duration: float, silences: list[tuple[float, float]], pad: float, min_phrase: float) -> tuple[list[Span], int]:
    regions = [region for region in speech_regions(duration, silences) if region.duration + 1e-6 >= min_phrase]
    dropped = len(speech_regions(duration, silences)) - len(regions)
    return pad_regions(regions, duration, pad), dropped


def plan_split(phrases: list[Phrase], spans: list[Span], markers: str) -> Plan:
    expected = len(phrases)
    found = len(spans)
    if markers not in {"auto", "yes", "no"}:
        raise ValueError(markers)
    use_markers = markers == "yes" or (markers == "auto" and found == expected * 2 and expected > 0)
    if found == expected and markers != "yes":
        return Plan("match", list(zip(phrases, spans)), [], [
            f"Matched {expected} phrases to {found} pieces.",
            "Listen to the first file. The number, if you said one, should not be in it.",
        ])
    if use_markers and found == expected * 2:
        pieces = list(zip(phrases, spans[1::2]))
        notes = [
            f"Found {found} pieces for {expected} phrases.",
            "Kept every second piece and treated the one before it as a spoken number.",
        ]
        long_markers = [
            phrases[index].id
            for index, (marker, phrase) in enumerate(zip(spans[0::2], spans[1::2]))
            if marker.duration > phrase.duration
        ]
        if long_markers:
            notes.append(
                "Some number pieces are longer than the phrase after them: "
                + ", ".join(long_markers[:12])
            )
        return Plan("markers", pieces, spans[0::2], notes)
    notes = [f"Expected {expected} phrases, found {found} pieces."]
    if found < expected:
        notes.append(f"{expected - found} phrases have no piece. A pause may be missing, so two phrases were cut as one.")
    else:
        notes.append(f"{found - expected} extra pieces. A pause inside a phrase, or a spoken number, can cause that.")
    notes.append("Files are numbered unmatched-001.mp3 and are not named with phrase ids.")
    return Plan("mismatch", [], spans, notes)


def probe_duration(source: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(source),
        ],
        check=False, capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise SystemExit(result.stderr.strip() or f"ffprobe could not read {source}")
    try:
        return float(result.stdout.strip())
    except ValueError as error:
        raise SystemExit(f"ffprobe returned no duration for {source}") from error


def detect_silences(source: Path, duration: float, noise_db: float, min_silence: float) -> tuple[list[tuple[float, float]], str]:
    result = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-i", str(source),
            "-af", f"silencedetect=noise={noise_db}dB:d={min_silence}",
            "-f", "null", "-",
        ],
        check=False, capture_output=True, text=True,
    )
    log = (result.stderr or "") + (result.stdout or "")
    if result.returncode != 0:
        raise SystemExit(log.strip() or f"ffmpeg could not scan {source}")
    return parse_silences(log, duration), log


def export_ffmpeg(source: Path, span: Span, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(source), "-ss", f"{span.start:.3f}", "-to", f"{span.end:.3f}",
            "-c:a", "libmp3lame", "-q:a", "4", str(dest),
        ],
        check=False, capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise SystemExit(result.stderr.strip() or f"ffmpeg could not write {dest}")


def export_spans(source: Path, items: list[tuple[str, Span]], out_dir: Path) -> str:
    try:
        from pydub import AudioSegment
    except ImportError:
        for name, span in items:
            export_ffmpeg(source, span, out_dir / f"{name}.mp3")
        return "ffmpeg"
    out_dir.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as handle:
        audio = AudioSegment.from_file(handle)
        for name, span in items:
            start = max(0, int(span.start * 1000))
            end = max(start, int(span.end * 1000))
            with (out_dir / f"{name}.mp3").open("wb") as output:
                audio[start:end].export(output, format="mp3", bitrate="128k")
    return "pydub"


def format_report(source: Path, phrases: list[Phrase], plan: Plan, dropped: int, settings: str) -> str:
    lines = [
        "Phrase split report",
        f"Source: {source}",
        settings,
        f"Phrases in the CSV: {len(phrases)}",
        f"Short pieces dropped: {dropped}",
        f"Result: {plan.kind}",
        *plan.notes,
        "",
    ]
    if plan.kind == "mismatch":
        lines.append("Pieces, longest first:")
        ranked = sorted(enumerate(plan.unused, start=1), key=lambda item: item[1].duration, reverse=True)
        for index, span in ranked:
            guess = phrases[index - 1].id if index <= len(phrases) else "(no phrase)"
            lines.append(
                f"  {index:03d}  {span.duration:5.2f}s  {span.start:7.2f}-{span.end:7.2f}  "
                f"would follow {guess} only if the count matched"
            )
    else:
        lines.append("Assigned pieces:")
        for phrase, span in plan.assigned:
            lines.append(f"  {phrase.id}  {span.duration:5.2f}s  {span.start:7.2f}-{span.end:7.2f}  {phrase.papiamentu}")
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Split one recording into phrase MP3s named by stable ids.")
    parser.add_argument("recording", type=Path, help="The long take, wav or mp3")
    parser.add_argument("--csv", type=Path, default=Path("docs/audio-recording-script.csv"))
    parser.add_argument("--out", type=Path, default=Path("build/phrase-audio"))
    parser.add_argument("--silence-db", type=float, default=-40.0, help="Noise floor. Quieter than this is a pause.")
    parser.add_argument("--min-silence", type=float, default=0.45, help="Pause length, in seconds, that separates phrases.")
    parser.add_argument("--min-phrase", type=float, default=0.25, help="Drop pieces shorter than this many seconds.")
    parser.add_argument("--pad", type=float, default=0.06, help="Keep this much of the pause on each end, in seconds.")
    parser.add_argument("--markers", choices=("auto", "yes", "no"), default="auto")
    parser.add_argument("--dry-run", action="store_true", help="Write the report only.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        raise SystemExit("ffmpeg and ffprobe are required")
    phrases = read_phrases(args.csv)
    duration = probe_duration(args.recording)
    silences, _log = detect_silences(args.recording, duration, args.silence_db, args.min_silence)
    spans, dropped = phrase_spans(duration, silences, args.pad, args.min_phrase)
    plan = plan_split(phrases, spans, args.markers)
    settings = (
        f"Settings: silence {args.silence_db} dB, pause {args.min_silence}s, "
        f"shortest piece {args.min_phrase}s, pad {args.pad}s, markers {args.markers}"
    )
    report = format_report(args.recording, phrases, plan, dropped, settings)
    print(report)
    if not args.dry_run:
        args.out.mkdir(parents=True, exist_ok=True)
        if plan.kind == "mismatch":
            items = [(f"unmatched-{index:03d}", span) for index, span in enumerate(plan.unused, start=1)]
        else:
            items = [(phrase.id, span) for phrase, span in plan.assigned]
        cutter = export_spans(args.recording, items, args.out)
        print(f"Wrote {len(items)} mp3 files to {args.out} with {cutter}")
    report_path = args.out / "split-report.txt"
    if args.dry_run and not args.out.exists():
        report_path = None
    if report_path is not None:
        args.out.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report, encoding="utf-8")
        print(f"Report: {report_path}")
    return 0 if plan.kind != "mismatch" else 2


if __name__ == "__main__":
    sys.exit(main())
