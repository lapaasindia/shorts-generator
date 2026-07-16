"""Flask routes for the podcast -> reel batch workflow.

Registered from web_app.py via register_podcast_routes(app, login_required,
current_user_fn) rather than a Flask Blueprint -- web_app.py has no existing
blueprint infrastructure (every route sits directly on `app`), so this file
matches that style instead of introducing one. login_required/current_user_fn
are passed in as parameters (not imported from web_app) to avoid a circular
import, since web_app.py is the one that imports this module.
"""
import os
import threading
from pathlib import Path
from typing import Dict, Optional

from flask import Flask, jsonify, render_template, request, send_file
from werkzeug.utils import secure_filename

from shorts_generator.local.downloader import download_youtube_local
from shorts_generator.local.transcriber import transcribe_local
from shorts_generator.podcast import ai_provider, clip_batch, preferences, style_catalog
from shorts_generator.podcast.models import (
    DATA_DIR,
    Clip,
    Episode,
    Segment,
    create_tables,
    get_db_session,
)

UPLOAD_VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi"}
UPLOAD_SUBTITLE_EXTENSIONS = {".srt", ".vtt"}

# Pollable background-job bookkeeping, mirroring web_app.py's jobs_lock/jobs
# pattern for the existing single-video pipeline.
podcast_jobs_lock = threading.Lock()
podcast_jobs: Dict[str, Dict] = {}


def _episode_storage_dir(episode_id: int) -> str:
    path = os.path.join(str(DATA_DIR), "podcast_episodes", str(episode_id))
    os.makedirs(path, exist_ok=True)
    return path


def _write_srt(transcript: dict, path: str) -> None:
    def fmt(seconds: float) -> str:
        total_ms = max(0, int(round(seconds * 1000)))
        h, rem_ms = divmod(total_ms, 3600_000)
        m, rem_ms = divmod(rem_ms, 60_000)
        s, ms = divmod(rem_ms, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    lines = []
    for idx, seg in enumerate(transcript.get("segments", []), start=1):
        lines.append(str(idx))
        lines.append(f"{fmt(float(seg['start']))} --> {fmt(float(seg['end']))}")
        lines.append(str(seg.get("text", "")).strip())
        lines.append("")
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def _utc_isoformat(value) -> Optional[str]:
    """Serialize a naive UTC datetime (all timestamps in this module come from
    datetime.utcnow()) with an explicit 'Z' so JS's Date parser doesn't
    misread it as local time."""
    return value.isoformat() + "Z" if value else None


def _episode_to_dict(episode: Episode) -> dict:
    return {
        "id": episode.id,
        "title": episode.title,
        "description": episode.description,
        "source_url": episode.source_url,
        "source_kind": episode.source_kind,
        "status": episode.status,
        "duration": episode.duration,
        "preset_id": episode.preset_id,
        "edit_template_id": episode.edit_template_id,
        "aspect_ratio": episode.aspect_ratio,
        "target_reel_count": episode.target_reel_count,
        "actual_reel_count": episode.actual_reel_count,
        "error_message": episode.error_message,
        "created_at": _utc_isoformat(episode.created_at),
        "processed_at": _utc_isoformat(episode.processed_at),
    }


def _segment_to_dict(segment: Segment) -> dict:
    return {
        "id": segment.id,
        "episode_id": segment.episode_id,
        "start_time": segment.start_time,
        "end_time": segment.end_time,
        "start_time_adjusted": segment.start_time_adjusted,
        "end_time_adjusted": segment.end_time_adjusted,
        "duration": segment.duration,
        "transcript": segment.transcript,
        "viral_score": segment.viral_score,
        "confidence_score": segment.confidence_score,
        "categories": segment.categories,
        "suggested_hook": segment.suggested_hook,
        "suggested_caption": segment.suggested_caption,
        "suggested_hashtags": segment.suggested_hashtags,
        "status": segment.status,
        "user_rating": segment.user_rating,
        "user_notes": segment.user_notes,
    }


def _clip_to_dict(clip: Clip) -> dict:
    return {
        "id": clip.id,
        "segment_id": clip.segment_id,
        "episode_id": clip.episode_id,
        "status": clip.status,
        "error_message": clip.error_message,
        "duration": clip.duration,
        "title": clip.title,
        "caption": clip.caption,
        "hashtags": clip.hashtags,
        "user_rating": clip.user_rating,
        "file_url": f"/podcast/clips/{clip.id}/file" if clip.file_path else None,
        "generated_at": clip.generated_at.isoformat() if clip.generated_at else None,
    }


def _run_episode_processing(episode_id: int, source_url: str, target_reel_count: int) -> None:
    """Background job: download (if a URL was given), transcribe (if no
    subtitle was uploaded), then rank viral moments into Segment rows."""
    db = get_db_session()
    subtitle_path = None
    try:
        episode = db.query(Episode).filter(Episode.id == episode_id).first()
        if not episode:
            return

        episode_dir = _episode_storage_dir(episode_id)

        if not episode.video_file and source_url:
            episode.status = "downloading"
            db.commit()
            try:
                episode.video_file = download_youtube_local(source_url, out_dir=episode_dir)
                db.commit()
            except Exception as exc:
                episode.status = "error"
                episode.error_message = f"Download failed: {exc}"[:1000]
                db.commit()
                return

        subtitle_path = episode.subtitle_file
        if not subtitle_path:
            episode.status = "processing"
            db.commit()
            try:
                transcript = transcribe_local(episode.video_file, out_dir=episode_dir)
                subtitle_path = os.path.join(episode_dir, "transcript.srt")
                _write_srt(transcript, subtitle_path)
                episode.subtitle_file = subtitle_path
                episode.duration = int(transcript.get("duration", 0))
                db.commit()
            except Exception as exc:
                episode.status = "error"
                episode.error_message = f"Transcription failed: {exc}"[:1000]
                db.commit()
                return
    finally:
        db.close()

    if subtitle_path:
        ai_provider.analyze_transcript_for_viral_moments(episode_id, subtitle_path, target_reel_count)


def register_podcast_routes(app: Flask, login_required, current_user_fn) -> None:
    create_tables()

    @app.get("/podcast")
    @login_required
    def podcast_page():
        return render_template("podcast.html")

    @app.get("/podcast/episodes")
    @login_required
    def podcast_list_episodes():
        db = get_db_session()
        try:
            episodes = (
                db.query(Episode)
                .filter(Episode.owner_username == current_user_fn())
                .order_by(Episode.created_at.desc())
                .all()
            )
            return jsonify({"episodes": [_episode_to_dict(e) for e in episodes]})
        finally:
            db.close()

    @app.post("/podcast/episodes")
    @login_required
    def podcast_create_episode():
        title = (request.form.get("title") or "").strip()
        source_url = (request.form.get("source_url") or "").strip()
        preset_id = request.form.get("preset_id") or "sudo"
        edit_template_id = request.form.get("edit_template_id") or "julian"
        aspect_ratio = request.form.get("aspect_ratio") or "9:16"
        try:
            target_reel_count = max(1, int(request.form.get("target_reel_count", "100")))
        except ValueError:
            target_reel_count = 100

        if not title:
            return jsonify({"error": "Title is required."}), 400

        upload = request.files.get("video_file")
        subtitle_upload = request.files.get("subtitle_file")

        if not (upload and upload.filename) and not source_url:
            return jsonify({"error": "Provide a YouTube URL or upload a video file."}), 400

        db = get_db_session()
        try:
            episode = Episode(
                owner_username=current_user_fn(),
                title=title,
                source_url=source_url or None,
                source_kind="youtube" if source_url else "upload",
                preset_id=preset_id,
                edit_template_id=edit_template_id,
                aspect_ratio=aspect_ratio,
                target_reel_count=target_reel_count,
                status="pending",
            )
            db.add(episode)
            db.commit()
            db.refresh(episode)
            episode_id = episode.id

            episode_dir = _episode_storage_dir(episode_id)

            if upload and upload.filename:
                suffix = Path(secure_filename(upload.filename)).suffix.lower()
                if suffix not in UPLOAD_VIDEO_EXTENSIONS:
                    db.delete(episode)
                    db.commit()
                    return jsonify({"error": "Unsupported video file type."}), 400
                video_path = os.path.join(episode_dir, f"source{suffix}")
                upload.save(video_path)
                episode.video_file = video_path
                episode.source_kind = "upload"

            if subtitle_upload and subtitle_upload.filename:
                suffix = Path(secure_filename(subtitle_upload.filename)).suffix.lower()
                if suffix not in UPLOAD_SUBTITLE_EXTENSIONS:
                    return jsonify({"error": "Unsupported subtitle file type."}), 400
                subtitle_path = os.path.join(episode_dir, f"subtitle{suffix}")
                subtitle_upload.save(subtitle_path)
                episode.subtitle_file = subtitle_path

            episode.status = "downloading" if source_url and not episode.video_file else "processing"
            db.commit()
        finally:
            db.close()

        thread = threading.Thread(
            target=_run_episode_processing,
            args=(episode_id, source_url, target_reel_count),
            daemon=True,
        )
        thread.start()

        return jsonify({"episode_id": episode_id}), 201

    @app.get("/podcast/episodes/<int:episode_id>")
    @login_required
    def podcast_episode_detail(episode_id):
        db = get_db_session()
        try:
            episode = db.query(Episode).filter(Episode.id == episode_id).first()
            if not episode:
                return jsonify({"error": "Episode not found"}), 404
            data = _episode_to_dict(episode)
            data["segment_counts"] = {
                "total": db.query(Segment).filter(Segment.episode_id == episode_id).count(),
                "pending": db.query(Segment).filter(
                    Segment.episode_id == episode_id, Segment.status == "pending"
                ).count(),
                "approved": db.query(Segment).filter(
                    Segment.episode_id == episode_id, Segment.status == "approved"
                ).count(),
            }
            return jsonify(data)
        finally:
            db.close()

    @app.get("/podcast/episodes/<int:episode_id>/segments")
    @login_required
    def podcast_list_segments(episode_id):
        status_filter = request.args.get("status")
        db = get_db_session()
        try:
            query = db.query(Segment).filter(Segment.episode_id == episode_id)
            if status_filter:
                query = query.filter(Segment.status == status_filter)
            segments = query.order_by(Segment.viral_score.desc()).all()
            return jsonify({"segments": [_segment_to_dict(s) for s in segments]})
        finally:
            db.close()

    @app.patch("/podcast/segments/<int:segment_id>")
    @login_required
    def podcast_update_segment(segment_id):
        payload = request.get_json(silent=True) or {}
        db = get_db_session()
        try:
            segment = db.query(Segment).filter(Segment.id == segment_id).first()
            if not segment:
                return jsonify({"error": "Segment not found"}), 404

            if "status" in payload:
                segment.status = payload["status"]
            if "start_time_adjusted" in payload:
                segment.start_time_adjusted = payload["start_time_adjusted"]
            if "end_time_adjusted" in payload:
                segment.end_time_adjusted = payload["end_time_adjusted"]
            if "user_notes" in payload:
                segment.user_notes = payload["user_notes"]

            rating = payload.get("user_rating")
            if rating:
                segment.user_rating = int(rating)
                episode = db.query(Episode).filter(Episode.id == segment.episode_id).first()
                owner = episode.owner_username if episode else current_user_fn()
                preferences.update_preferences_from_rating(db, segment_id, int(rating), owner)

            db.commit()
            return jsonify(_segment_to_dict(segment))
        finally:
            db.close()

    @app.post("/podcast/segments/<int:segment_id>/generate-clip")
    @login_required
    def podcast_generate_clip(segment_id):
        db = get_db_session()
        try:
            segment = db.query(Segment).filter(Segment.id == segment_id).first()
            if not segment:
                return jsonify({"error": "Segment not found"}), 404
            clip = Clip(segment_id=segment.id, episode_id=segment.episode_id, status="generating")
            db.add(clip)
            segment.status = "approved"
            db.commit()
            db.refresh(clip)
            clip_id = clip.id
        finally:
            db.close()

        thread = threading.Thread(
            target=clip_batch.generate_clip_batch, args=([clip_id],), daemon=True
        )
        thread.start()
        return jsonify({"clip_id": clip_id}), 201

    @app.get("/podcast/clips")
    @login_required
    def podcast_list_clips():
        episode_id = request.args.get("episode_id", type=int)
        status_filter = request.args.get("status")
        db = get_db_session()
        try:
            query = db.query(Clip)
            if episode_id:
                query = query.filter(Clip.episode_id == episode_id)
            if status_filter:
                query = query.filter(Clip.status == status_filter)
            clips = query.order_by(Clip.generated_at.desc()).all()
            return jsonify({"clips": [_clip_to_dict(c) for c in clips]})
        finally:
            db.close()

    @app.get("/podcast/clips/<int:clip_id>/file")
    @login_required
    def podcast_clip_file(clip_id):
        db = get_db_session()
        try:
            clip = db.query(Clip).filter(Clip.id == clip_id).first()
            if not clip or not clip.file_path or not os.path.exists(clip.file_path):
                return jsonify({"error": "Clip file not available"}), 404
            return send_file(clip.file_path, mimetype="video/mp4")
        finally:
            db.close()

    @app.get("/podcast/preferences")
    @login_required
    def podcast_get_preferences():
        db = get_db_session()
        try:
            prefs = preferences.get_or_create_prefs(db, current_user_fn())
            return jsonify({
                "pref_hooks": prefs.pref_hooks,
                "pref_comedy": prefs.pref_comedy,
                "pref_insights": prefs.pref_insights,
                "pref_emotional": prefs.pref_emotional,
                "pref_controversial": prefs.pref_controversial,
                "pref_quotable": prefs.pref_quotable,
                "preferred_min_duration": prefs.preferred_min_duration,
                "preferred_max_duration": prefs.preferred_max_duration,
                "data_points": prefs.data_points,
            })
        finally:
            db.close()

    @app.get("/podcast/preferences/instructions")
    @login_required
    def podcast_preference_instructions():
        db = get_db_session()
        try:
            text = preferences.get_preference_instructions(db, current_user_fn())
            return jsonify({"instructions": text})
        finally:
            db.close()

    @app.get("/podcast/style-catalog")
    @login_required
    def podcast_style_catalog():
        return jsonify(style_catalog.get_style_catalog())

    @app.post("/podcast/episodes/<int:episode_id>/manual-ai-import")
    @login_required
    def podcast_manual_ai_import(episode_id):
        payload = request.get_json(silent=True) or {}
        result = ai_provider.import_manual_ai_response(episode_id, payload)
        return jsonify(result), (400 if "error" in result else 200)
