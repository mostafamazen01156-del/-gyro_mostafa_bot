from pathlib import Path

from yt_dlp import YoutubeDL


MAX_VIDEO_BYTES = 49 * 1024 * 1024


def download_tiktok_video(url: str, output_dir: str) -> str:
    """Download a publicly accessible TikTok video and return its local path."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    options = {
        "format": "best[ext=mp4]/best",
        "outtmpl": str(output_path / "%(id)s.%(ext)s"),
        "noplaylist": True,
        "max_filesize": MAX_VIDEO_BYTES,
        "socket_timeout": 25,
        "retries": 2,
        "fragment_retries": 2,
        "quiet": True,
        "no_warnings": True,
        "restrictfilenames": True,
    }

    with YoutubeDL(options) as downloader:
        info = downloader.extract_info(url, download=True)
        downloaded_path = downloader.prepare_filename(info)

    video_path = Path(downloaded_path)
    if not video_path.is_file():
        candidates = [path for path in output_path.iterdir() if path.is_file()]
        if not candidates:
            raise RuntimeError("yt-dlp did not produce a video file")
        video_path = max(candidates, key=lambda path: path.stat().st_mtime)

    if video_path.stat().st_size > MAX_VIDEO_BYTES:
        raise RuntimeError("Video is too large to send")
    if video_path.stat().st_size == 0:
        raise RuntimeError("Downloaded video is empty")

    return str(video_path)
