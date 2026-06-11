# YouTube Downloader

A command-line tool to download YouTube videos and playlists in the best available quality, built on top of [yt-dlp](https://github.com/yt-dlp/yt-dlp).

## Requirements

- Python 3.10+
- [yt-dlp](https://github.com/yt-dlp/yt-dlp): `pip install -U "yt-dlp[default]"`
- [ffmpeg](https://ffmpeg.org/) (to merge video and audio streams): `brew install ffmpeg`
- A JavaScript runtime for full YouTube support: `brew install deno`

## Setup

```bash
python -m venv venv
source venv/bin/activate
pip install -U "yt-dlp[default]"
```

## Usage

```bash
# Single video
python ytb_dlder.py "https://www.youtube.com/watch?v=VIDEO_ID"

# Full playlist
python ytb_dlder.py "PLAYLIST_URL" --playlist

# Limit quality and choose output directory
python ytb_dlder.py "URL" --output ./my_videos --quality 720

# Throttle download speed (recommended for large playlists)
python ytb_dlder.py "URL" --playlist --rate-limit 5M

# Interactive mode (prompted for URL)
python ytb_dlder.py
```

## Options

| Flag           | Short | Default        | Description                                      |
| -------------- | ----- | -------------- | ------------------------------------------------ |
| `--output`     | `-o`  | `./downloads`  | Directory where files are saved                  |
| `--quality`    | `-q`  | best available | Maximum video height (e.g. `1080`, `720`, `480`) |
| `--playlist`   | `-p`  | —              | Download the entire playlist                     |
| `--rate-limit` | `-r`  | —              | Cap download speed (e.g. `5M`, `500K`)           |

## Output structure

Single video:

```
downloads/
  Video Title [VIDEO_ID].mp4
```

Playlist (`--playlist`):

```
downloads/
  Playlist Title/
    001 - First Video [ID].mp4
    002 - Second Video [ID].mp4
    download_archive.txt   ← lets you resume an interrupted download
```

All files are saved as MP4. Playlists keep a `download_archive.txt` so re-running the command skips already-downloaded videos.
