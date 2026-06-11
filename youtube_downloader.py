#!/usr/bin/env python3
"""
YouTube video and playlist downloader.

Downloads a YouTube video or an entire playlist from a URL passed as a
command-line argument or entered interactively. Built on top of yt-dlp, the
de-facto standard tool for programmatic video extraction in 2026.

Requirements:
    pip install -U "yt-dlp[default]"
    ffmpeg must be installed and available on the system PATH
    (needed to merge the separate video and audio streams).
    A JavaScript runtime (e.g. Deno) must be installed for full YouTube
    support: brew install deno

Usage:
    python youtube_downloader.py "https://www.youtube.com/watch?v=VIDEO_ID"
    python youtube_downloader.py "PLAYLIST_URL" --playlist
    python youtube_downloader.py "URL" --output ./my_videos --quality 720
    python youtube_downloader.py            # interactive mode
"""

import argparse
import sys
from pathlib import Path

try:
    import yt_dlp
    from yt_dlp.utils import DownloadError
except ImportError:
    sys.exit(
        'The "yt-dlp" package is not installed.\n'
        'Install it with: pip install -U "yt-dlp[default]"'
    )


def build_format_selector(quality: str | None) -> str:
    """Return a yt-dlp format selector string.

    If a maximum height is requested (e.g. "720"), restrict the video stream
    to that height; otherwise pick the best available video and audio.
    The "/best" fallback guarantees a result even when no separate
    video+audio combination is available.
    """
    if quality:
        return f"bestvideo[height<={quality}]+bestaudio/best[height<={quality}]/best"
    return "bestvideo+bestaudio/best"


def build_output_template(output_path: str, is_playlist: bool) -> str:
    """Return the output filename template.

    For a playlist, group the files inside a sub-folder named after the
    playlist and prefix each file with its index so the original order is
    preserved. For a single video, save directly under the output directory.
    The video id is always included: titles can collide, ids cannot.
    """
    if is_playlist:
        return f"{output_path}/%(playlist_title)s/%(playlist_index)03d - %(title)s [%(id)s].%(ext)s"
    return f"{output_path}/%(title)s [%(id)s].%(ext)s"


def progress_hook(status: dict) -> None:
    """Display lightweight download progress feedback."""
    if status["status"] == "downloading":
        # _percent_str / _speed_str are pre-formatted strings provided by yt-dlp.
        percent = status.get("_percent_str", "").strip()
        speed = status.get("_speed_str", "").strip()
        filename = Path(status.get("filename", "")).name
        print(f"\r{filename[:40]:<40} {percent} at {speed}", end="", flush=True)
    elif status["status"] == "finished":
        print("\nFinished, merging streams if needed...")


def download(
    url: str,
    output_path: str = "downloads",
    quality: str | None = None,
    is_playlist: bool = False,
    rate_limit: str | None = None,
) -> bool:
    """Download a single video or a full playlist from the given URL.

    Args:
        url: The YouTube (or other supported site) URL.
        output_path: Directory where the file(s) will be saved.
        quality: Optional maximum video height (e.g. "1080", "720").
        is_playlist: When True, download every entry of the playlist;
            when False, download only the single video even if the URL
            also references a playlist.
        rate_limit: Optional maximum download rate (e.g. "5M" for 5 MiB/s)
            to avoid being throttled by YouTube on large playlists.

    Returns:
        True on success, False on failure.
    """
    # Ensure the output directory exists before downloading.
    Path(output_path).mkdir(parents=True, exist_ok=True)

    ydl_opts = {
        "format": build_format_selector(quality),
        "outtmpl": build_output_template(output_path, is_playlist),
        "merge_output_format": "mp4",
        "progress_hooks": [progress_hook],
        # noplaylist is the inverse of is_playlist: when downloading a playlist
        # we must NOT restrict extraction to a single video.
        "noplaylist": not is_playlist,
        "ignoreerrors": is_playlist,  # On a playlist, skip a failing video and continue.
        "quiet": True,                # Suppress yt-dlp's own logging; we use the hook instead.
        "no_warnings": True,
        "retries": 3,                 # Retry on transient network errors.
    }

    # Keep a record of completed downloads so an interrupted playlist can be
    # resumed without re-downloading anything already fetched.
    if is_playlist:
        archive_path = Path(output_path) / "download_archive.txt"
        ydl_opts["download_archive"] = str(archive_path)

    # Throttle the download rate when requested (recommended for large playlists).
    if rate_limit:
        ydl_opts["ratelimit"] = parse_rate_limit(rate_limit)

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            # Probe the metadata first so we can report what is being downloaded.
            info = ydl.extract_info(url, download=False)

            if is_playlist and info.get("entries") is not None:
                playlist_title = info.get("title", "unknown playlist")
                # entries can contain None for unavailable videos; filter them out.
                count = len([entry for entry in info["entries"] if entry])
                print(f"Playlist : {playlist_title}")
                print(f"Videos   : {count}")
            else:
                print(f"Title    : {info.get('title', 'unknown title')}")
                print(f"Channel  : {info.get('uploader', 'unknown channel')}")
            print("-" * 50)

            # Perform the actual download.
            ydl.download([url])

        print(f"\nSaved to: {Path(output_path).resolve()}")
        return True

    except DownloadError as exc:
        print(f"\nDownload error: {exc}", file=sys.stderr)
        return False
    except Exception as exc:  # noqa: BLE001 - surface any unexpected error to the user.
        print(f"\nUnexpected error: {exc}", file=sys.stderr)
        return False


def parse_rate_limit(value: str) -> int:
    """Convert a human-readable rate limit (e.g. "5M", "500K") to bytes/second.

    yt-dlp's ratelimit option expects an integer number of bytes per second,
    so this helper translates the convenient suffix notation accepted on the
    command line.
    """
    value = value.strip().upper()
    multipliers = {"K": 1024, "M": 1024 ** 2, "G": 1024 ** 3}
    if value and value[-1] in multipliers:
        return int(float(value[:-1]) * multipliers[value[-1]])
    return int(value)


def parse_arguments() -> argparse.Namespace:
    """Define and parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Download a YouTube video or playlist from its URL."
    )
    parser.add_argument(
        "url",
        nargs="?",
        help="The YouTube video or playlist URL. If omitted, you will be prompted for it.",
    )
    parser.add_argument(
        "-o", "--output",
        default="downloads",
        help="Output directory (default: ./downloads).",
    )
    parser.add_argument(
        "-q", "--quality",
        default=None,
        help="Maximum video height, e.g. 1080, 720, 480 (default: best available).",
    )
    parser.add_argument(
        "-p", "--playlist",
        action="store_true",
        help="Download the entire playlist referenced by the URL.",
    )
    parser.add_argument(
        "-r", "--rate-limit",
        default=None,
        help="Limit download speed, e.g. 5M or 500K (recommended for large playlists).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_arguments()

    # Fall back to interactive input when no URL is supplied on the command line.
    url = args.url or input("Enter the YouTube URL: ").strip()
    if not url:
        sys.exit("No URL provided.")

    success = download(
        url,
        output_path=args.output,
        quality=args.quality,
        is_playlist=args.playlist,
        rate_limit=args.rate_limit,
    )
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()