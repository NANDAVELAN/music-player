# Music Player

A desktop music player in Python. Point it at your music folders and it builds a searchable library from the songs' tags, with playlists and album art.

## Features

- **Library.** Add any folder and it finds every MP3, OGG, WAV and FLAC file inside, including subfolders. It reads the title, artist, album, genre, year and length from each file's tags, and uses the file name when a song has no title. Rescanning updates songs without making duplicates.
- **SQLite storage.** Songs and playlists live in `library.db`, so the library is there the next time you open the app.
- **Playlists.** Create and delete playlists, right-click songs to add them, and remove songs. Playlists keep their order.
- **Search** across title, artist and album as you type.
- **Playback.** Play, pause, stop, next and previous; a seek bar, volume, and automatic play of the next song. Double-click a song to play it, or press Space to pause.
- **Now playing** panel with the embedded album art.

## Run it

You need Python 3.10 or later.

```bash
pip install -r requirements.txt
python player.py
```

Click **Add music folder…** and choose a folder with songs.

## Files

| File | Role |
|---|---|
| [`library.py`](library.py) | Scans folders, reads tags and album art, stores songs and playlists in SQLite |
| [`player.py`](player.py) | The Tkinter window and playback with pygame |
| [`test_library.py`](test_library.py) | Tests for scanning, search and playlists |

## Tests

```bash
python -m unittest -v
```

## History

My first version (the first commit) played one hard-coded song and showed its album art. This version adds the library, playlists, search and full playback controls.
