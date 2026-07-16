---
name: fanpage-reel-factory
description: Turn long podcasts, interviews, webinars, or talking-head videos into batches of viral-style vertical reels for fan pages. Use when the user asks to create reels/shorts from long video, generate multiple reel templates, make nonlinear cold-open podcast clips, build or improve an app for automated reel generation, or learn from previous reel outputs and performance.
---

# Fanpage Reel Factory

## Core Workflow

Use a repeatable reel factory, not one-off manual cutting:

1. Inspect source media with `ffprobe`/`ffmpeg`: duration, frame size, fps, audio streams, file size.
2. Prepare a workspace with `audio/`, `transcripts/`, `reports/`, `work/`, `renders/`, and `thumbnails/`.
3. Extract clean mono 16 kHz WAV for transcription.
4. Transcribe the whole source, preferring roman-English/Hinglish captions when Hindi speech is mixed with English and the audience expects readable reel captions.
5. Select high-retention moments by scoring strong claims, numbers, contrarian lines, fear/desire, student/business money angles, and quotable one-liners.
6. Build each reel as a nonlinear edit: open with the strongest punchline from inside the clip, then jump to the surrounding context.
7. Render each reel in 9:16 `1080x1920` with burned-in hook text, readable captions, loudness normalization, and several template variants.
8. Generate a manifest, contact sheet, and `best_of` set so the user can post quickly and compare templates.

For detailed tactics, app roadmap, and learn-loop instructions, read [references/reel_pipeline.md](references/reel_pipeline.md).

## Current Prototype

The working prototype created from Sahil sir's podcast lives at:

`/Users/lapaasoffice/Movies/Fan page reel`

Important artifacts:

- `scripts/transcribe_podcast.py`: MLX Whisper transcription pattern.
- `scripts/curate_reel_plan.py`: diversified clip plan and nonlinear cold-open structure.
- `scripts/render_reels.py`: 10-template ffmpeg renderer.
- `reports/reel_manifest.md`: example source-time manifest.
- `reports/reel_contact_sheet.jpg`: visual QA contact sheet.
- `renders/best_of/`: recommended first-post set.

When making an app, treat these scripts as the first backend prototype. Generalize hard-coded source paths, expose template config as data, and store reel plans/performance in a database.

## Defaults

- Use `ffmpeg` through a local `.bin/ffmpeg` shim when system `ffmpeg` is missing.
- Prefer Apple Silicon-friendly transcription such as `mlx-whisper` when available.
- Render final MP4s as H.264, `1080x1920`, 30 fps, AAC 48 kHz.
- Keep hooks short, direct, and top-aligned; keep captions lower-third and high contrast.
- Create more variants than the user asks for when they explicitly want fan-page testing.

## Validation

Before declaring success:

- Confirm rendered file count equals `reels * templates`.
- Check no MP4 is zero bytes.
- Probe at least three sample files for `1080x1920` video and AAC audio.
- Build and visually inspect a contact sheet.
- Create a `best_of` folder with one recommended version per reel.
