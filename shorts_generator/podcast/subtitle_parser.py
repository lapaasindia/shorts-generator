"""
Subtitle Parser - Parse SRT/VTT files into structured data.

Ported verbatim from the ReelMaker prototype (pure regex/dataclass, zero
framework coupling).
"""
import re
from typing import List, Tuple
from dataclasses import dataclass


@dataclass
class SubtitleEntry:
    """Single subtitle entry with timing and text."""
    index: int
    start_time: float  # seconds
    end_time: float    # seconds
    text: str


def parse_srt(file_path: str) -> List[SubtitleEntry]:
    """
    Parse an SRT subtitle file.

    Returns:
        List of SubtitleEntry objects
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Split into blocks
    blocks = re.split(r'\n\n+', content.strip())
    entries = []

    for block in blocks:
        lines = block.strip().split('\n')
        if len(lines) < 3:
            continue

        try:
            # Index
            index = int(lines[0].strip())

            # Timestamp: 00:00:00,000 --> 00:00:00,000
            time_match = re.match(
                r'(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})',
                lines[1].strip()
            )

            if not time_match:
                continue

            start_time = (
                int(time_match.group(1)) * 3600 +
                int(time_match.group(2)) * 60 +
                int(time_match.group(3)) +
                int(time_match.group(4)) / 1000
            )

            end_time = (
                int(time_match.group(5)) * 3600 +
                int(time_match.group(6)) * 60 +
                int(time_match.group(7)) +
                int(time_match.group(8)) / 1000
            )

            # Text (may span multiple lines)
            text = ' '.join(lines[2:]).strip()
            # Remove HTML tags
            text = re.sub(r'<[^>]+>', '', text)

            entries.append(SubtitleEntry(
                index=index,
                start_time=start_time,
                end_time=end_time,
                text=text
            ))

        except (ValueError, IndexError):
            continue

    return entries


def parse_vtt(file_path: str) -> List[SubtitleEntry]:
    """
    Parse a VTT subtitle file.

    Returns:
        List of SubtitleEntry objects
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Remove WEBVTT header
    content = re.sub(r'^WEBVTT.*?\n\n', '', content, flags=re.DOTALL)

    # Split into blocks
    blocks = re.split(r'\n\n+', content.strip())
    entries = []
    index = 0

    for block in blocks:
        lines = block.strip().split('\n')
        if len(lines) < 2:
            continue

        # Find timestamp line
        time_line_idx = 0
        for i, line in enumerate(lines):
            if '-->' in line:
                time_line_idx = i
                break

        try:
            # Timestamp: 00:00:00.000 --> 00:00:00.000
            time_match = re.match(
                r'(\d{2}):(\d{2}):(\d{2})[.,](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[.,](\d{3})',
                lines[time_line_idx].strip()
            )

            if not time_match:
                # Try mm:ss.ms format
                time_match = re.match(
                    r'(\d{2}):(\d{2})[.,](\d{3})\s*-->\s*(\d{2}):(\d{2})[.,](\d{3})',
                    lines[time_line_idx].strip()
                )
                if time_match:
                    start_time = (
                        int(time_match.group(1)) * 60 +
                        int(time_match.group(2)) +
                        int(time_match.group(3)) / 1000
                    )
                    end_time = (
                        int(time_match.group(4)) * 60 +
                        int(time_match.group(5)) +
                        int(time_match.group(6)) / 1000
                    )
                else:
                    continue
            else:
                start_time = (
                    int(time_match.group(1)) * 3600 +
                    int(time_match.group(2)) * 60 +
                    int(time_match.group(3)) +
                    int(time_match.group(4)) / 1000
                )
                end_time = (
                    int(time_match.group(5)) * 3600 +
                    int(time_match.group(6)) * 60 +
                    int(time_match.group(7)) +
                    int(time_match.group(8)) / 1000
                )

            # Text
            text = ' '.join(lines[time_line_idx + 1:]).strip()
            text = re.sub(r'<[^>]+>', '', text)

            index += 1
            entries.append(SubtitleEntry(
                index=index,
                start_time=start_time,
                end_time=end_time,
                text=text
            ))

        except (ValueError, IndexError):
            continue

    return entries


def parse_subtitle_file(file_path: str) -> List[SubtitleEntry]:
    """
    Parse a subtitle file (auto-detect format).

    Args:
        file_path: Path to SRT or VTT file

    Returns:
        List of SubtitleEntry objects
    """
    if file_path.lower().endswith('.vtt'):
        return parse_vtt(file_path)
    else:
        return parse_srt(file_path)


def get_transcript_with_timestamps(entries: List[SubtitleEntry]) -> str:
    """
    Convert subtitle entries to a transcript with timestamps.
    Format: [MM:SS] Text
    """
    lines = []
    for entry in entries:
        minutes = int(entry.start_time // 60)
        seconds = int(entry.start_time % 60)
        lines.append(f"[{minutes:02d}:{seconds:02d}] {entry.text}")
    return '\n'.join(lines)


def get_transcript_chunks(
    entries: List[SubtitleEntry],
    chunk_duration: int = 600  # 10 minutes
) -> List[Tuple[float, float, str]]:
    """
    Split transcript into chunks for AI processing.

    Returns:
        List of (start_time, end_time, transcript_text) tuples
    """
    if not entries:
        return []

    chunks = []
    current_chunk_start = entries[0].start_time
    current_texts = []

    for entry in entries:
        if entry.start_time - current_chunk_start >= chunk_duration and current_texts:
            # Save current chunk
            chunk_text = get_transcript_with_timestamps([e for e in entries if current_chunk_start <= e.start_time < entry.start_time])
            chunks.append((current_chunk_start, entry.start_time, chunk_text))

            # Start new chunk
            current_chunk_start = entry.start_time
            current_texts = []

        current_texts.append(entry)

    # Add final chunk
    if current_texts:
        chunk_text = get_transcript_with_timestamps(current_texts)
        chunks.append((current_chunk_start, entries[-1].end_time, chunk_text))

    return chunks
