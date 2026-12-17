"""Unified public-media inspection and download helpers for MOSTAFA AI.

This module uses yt-dlp's public Python API. It does not bypass DRM, logins,
paywalls, or site access controls. FFmpeg is optional for separate-stream
merging and audio conversion.
"""
import os
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp

from config import DATABASE_PATH

MAX_TELEGRAM_UPLOAD_BYTES = 49 * 1024 * 1024
MAX_PLAYLIST_ITEMS = 10


def _validate_url(url):
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("أرسل رابط HTTP أو HTTPS صالح.")
    return url.strip()


def _ydl_options(output_dir=None, extra=None):
    options = {
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 20,
        "retries": 2,
        "fragment_retries": 2,
        "ignoreerrors": False,
        "noplaylist": False,
    }
    if output_dir:
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        options["outtmpl"] = str(Path(output_dir) / "%(extractor)s_%(id)s.%(ext)s")
        options["restrictfilenames"] = True
    if extra:
        options.update(extra)
    return options


def inspect_media_url(url):
    """Return sanitized metadata and available video/audio/subtitle choices."""
    url = _validate_url(url)
    with yt_dlp.YoutubeDL(_ydl_options(extra={"skip_download": True, "extract_flat": False})) as ydl:
        info = ydl.extract_info(url, download=False)
    if not info:
        raise RuntimeError("الموقع لم يرجع معلومات قابلة للقراءة.")
    entries = info.get("entries")
    if entries is not None:
        videos = [e for e in entries if e][:MAX_PLAYLIST_ITEMS]
        return {
            "kind": "playlist",
            "title": str(info.get("title") or "Playlist")[:250],
            "webpage_url": info.get("webpage_url") or url,
            "count": info.get("playlist_count") or len(videos),
            "entries": [
                {"id": e.get("id"), "title": str(e.get("title") or "بدون عنوان")[:180],
                 "url": e.get("webpage_url") or e.get("url")}
                for e in videos
            ],
        }

    formats = info.get("formats") or []
    heights = sorted({
        int(f["height"]) for f in formats
        if f.get("height") and f.get("vcodec") != "none"
    }, reverse=True)
    audio_formats = [
        {"format_id": str(f.get("format_id")), "ext": f.get("ext"),
         "abr": f.get("abr"), "acodec": f.get("acodec")}
        for f in formats if f.get("acodec") not in (None, "none")
        and f.get("vcodec") == "none"
    ]
    subtitles = sorted(set((info.get("subtitles") or {}).keys()) |
                       set((info.get("automatic_captions") or {}).keys()))
    return {
        "kind": "video" if formats else "unknown",
        "id": str(info.get("id") or "")[:100],
        "title": str(info.get("title") or "Video")[:250],
        "webpage_url": info.get("webpage_url") or url,
        "extractor": str(info.get("extractor_key") or info.get("extractor") or "Unknown")[:100],
        "duration": info.get("duration"),
        "width": info.get("width"),
        "height": info.get("height"),
        "fps": info.get("fps"),
        "filesize": info.get("filesize") or info.get("filesize_approx"),
        "thumbnail": info.get("thumbnail"),
        "description": str(info.get("description") or "")[:1200],
        "view_count": info.get("view_count"),
        "formats": formats,
        "heights": heights,
        "audio_formats": audio_formats,
        "subtitles": subtitles,
        "is_live": bool(info.get("is_live")),
    }


def format_label(height, info):
    candidates = [f for f in info.get("formats", [])
                  if f.get("height") == height and f.get("vcodec") != "none"]
    best = max(candidates, key=lambda f: (f.get("tbr") or 0, f.get("fps") or 0), default={})
    ext = best.get("ext") or "source"
    fps = best.get("fps")
    size = best.get("filesize") or best.get("filesize_approx")
    size_text = f" • {size / 1048576:.1f} MB" if size else ""
    fps_text = f" • {fps:g} FPS" if fps else ""
    return f"{height}p • {ext}{fps_text}{size_text}"


def download_media(url, output_dir, height=None, audio_only=False, playlist_item=None):
    """Download a selected source format; no video re-encoding is performed."""
    url = _validate_url(url)
    if audio_only:
        selector = "bestaudio/best"
        postprocessors = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3",
                           "preferredquality": "0"}]
    elif height:
        selector = f"bv*[height={int(height)}]+ba/b[height={int(height)}]"
        postprocessors = [{"key": "FFmpegMerger"}]
    else:
        selector = "bv*+ba/b"
        postprocessors = [{"key": "FFmpegMerger"}]
    extra = {"format": selector, "merge_output_format": "mp4",
             "max_filesize": MAX_TELEGRAM_UPLOAD_BYTES,
             "postprocessors": postprocessors}
    if playlist_item is not None:
        extra["playlist_items"] = str(int(playlist_item))
        extra["noplaylist"] = True
    with yt_dlp.YoutubeDL(_ydl_options(output_dir, extra)) as ydl:
        info = ydl.extract_info(url, download=True)
        if info and info.get("entries"):
            info = next((e for e in info["entries"] if e), None)
        if not info:
            raise RuntimeError("لم يكتمل تنزيل الوسيط.")
        path = Path(ydl.prepare_filename(info))
        if not path.is_file():
            candidates = [p for p in Path(output_dir).iterdir() if p.is_file()
                          and not p.name.endswith((".part", ".ytdl"))]
            if not candidates:
                raise RuntimeError("لم يتم إنشاء ملف بعد التحميل.")
            path = max(candidates, key=lambda p: p.stat().st_mtime)
        if path.stat().st_size > MAX_TELEGRAM_UPLOAD_BYTES:
            raise RuntimeError("الملف أكبر من حد الإرسال الحالي عبر Telegram Bot API.")
        if path.stat().st_size <= 0:
            raise RuntimeError("الملف الناتج فارغ.")
        return str(path), info


def save_media_history(user_id, url, title, action, file_size=0):
    with sqlite3.connect(DATABASE_PATH, timeout=20) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS media_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                url TEXT NOT NULL,
                title TEXT NOT NULL,
                action TEXT NOT NULL,
                file_size INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute(
            "INSERT INTO media_history (user_id,url,title,action,file_size) VALUES (?,?,?,?,?)",
            (int(user_id), str(url)[:2000], str(title)[:250], str(action)[:40], max(0, int(file_size)))
        )


def get_media_history(user_id, limit=10):
    with sqlite3.connect(DATABASE_PATH, timeout=20) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("""
            CREATE TABLE IF NOT EXISTS media_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                url TEXT NOT NULL,
                title TEXT NOT NULL,
                action TEXT NOT NULL,
                file_size INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        rows = conn.execute(
            "SELECT title, action, file_size, created_at FROM media_history "
            "WHERE user_id=? ORDER BY id DESC LIMIT ?", (int(user_id), max(1, min(50, int(limit))))
        ).fetchall()
    return [dict(row) for row in rows]


def get_media_stats():
    with sqlite3.connect(DATABASE_PATH, timeout=20) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS media_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                url TEXT NOT NULL,
                title TEXT NOT NULL,
                action TEXT NOT NULL,
                file_size INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        return conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(file_size),0) FROM media_history"
        ).fetchone()


def download_subtitle(url, output_dir, language):
    """Download one available subtitle track without downloading or changing the video."""
    url = _validate_url(url)
    language = str(language or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,24}", language):
        raise ValueError("رمز لغة الترجمة غير صالح.")
    options = _ydl_options(output_dir, {
        "skip_download": True,
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": [language],
        "subtitlesformat": "best",
    })
    with yt_dlp.YoutubeDL(options) as ydl:
        ydl.download([url])
    files = [p for p in Path(output_dir).iterdir() if p.is_file()
             and p.suffix.lower() in {".vtt", ".srt", ".ass", ".lrc"}]
    if not files:
        raise RuntimeError("لم أجد ملف ترجمة متاحًا باللغة المختارة.")
    return [str(p) for p in sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)[:3]]
