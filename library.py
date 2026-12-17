"""Music library: scans folders for audio files, reads their tags and keeps songs and playlists in SQLite."""

import os
import sqlite3

from tinytag import TinyTag

AUDIO_EXTENSIONS = {".mp3", ".ogg", ".wav", ".flac"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS songs (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    path     TEXT NOT NULL UNIQUE,
    title    TEXT NOT NULL,
    artist   TEXT,
    album    TEXT,
    genre    TEXT,
    year     TEXT,
    duration REAL
);
CREATE TABLE IF NOT EXISTS playlists (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS playlist_songs (
    playlist_id INTEGER NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
    song_id     INTEGER NOT NULL REFERENCES songs(id) ON DELETE CASCADE,
    position    INTEGER NOT NULL,
    PRIMARY KEY (playlist_id, song_id)
);
"""

SONG_COLUMNS = "s.id, s.path, s.title, s.artist, s.album, s.genre, s.year, s.duration"


def read_tags(path):
    """Return the song's tags. A file without tags is named after its file name."""
    try:
        tag = TinyTag.get(path)
    except Exception:
        tag = None
    title = (tag and tag.title) or os.path.splitext(os.path.basename(path))[0]
    return {
        "title": title.strip(),
        "artist": tag and tag.artist,
        "album": tag and tag.album,
        "genre": tag and tag.genre,
        "year": tag and tag.year,
        "duration": tag and tag.duration,
    }


def read_cover(path):
    """Return the embedded album art as bytes, or None."""
    try:
        image = TinyTag.get(path, image=True).images.any
    except Exception:
        return None
    return image.data if image else None


class Library:
    def __init__(self, db_path="library.db"):
        self.db = sqlite3.connect(db_path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    # Songs

    def scan(self, folder):
        """Add or refresh every audio file under folder. Returns how many files were found."""
        found = 0
        for root, _, files in os.walk(folder):
            for name in files:
                if os.path.splitext(name)[1].lower() not in AUDIO_EXTENSIONS:
                    continue
                path = os.path.abspath(os.path.join(root, name))
                tags = read_tags(path)
                self.db.execute(
                    "INSERT INTO songs (path, title, artist, album, genre, year, duration)"
                    " VALUES (:path, :title, :artist, :album, :genre, :year, :duration)"
                    " ON CONFLICT(path) DO UPDATE SET title=:title, artist=:artist, album=:album,"
                    " genre=:genre, year=:year, duration=:duration",
                    {"path": path, **tags},
                )
                found += 1
        self.db.commit()
        return found

    def remove_missing(self):
        """Drop songs whose files were deleted or moved. Returns how many were removed."""
        missing = [r["id"] for r in self.db.execute("SELECT id, path FROM songs") if not os.path.exists(r["path"])]
        self.db.executemany("DELETE FROM songs WHERE id = ?", [(i,) for i in missing])
        self.db.commit()
        return len(missing)

    def songs(self, search=""):
        like = f"%{search}%"
        return self.db.execute(
            f"SELECT {SONG_COLUMNS} FROM songs s"
            " WHERE s.title LIKE ? OR s.artist LIKE ? OR s.album LIKE ?"
            " ORDER BY s.artist COLLATE NOCASE, s.album COLLATE NOCASE, s.title COLLATE NOCASE",
            (like, like, like),
        ).fetchall()

    # Playlists

    def playlists(self):
        return self.db.execute("SELECT id, name FROM playlists ORDER BY name COLLATE NOCASE").fetchall()

    def create_playlist(self, name):
        name = name.strip()
        if not name:
            raise ValueError("A playlist needs a name.")
        try:
            cursor = self.db.execute("INSERT INTO playlists (name) VALUES (?)", (name,))
        except sqlite3.IntegrityError:
            raise ValueError(f"A playlist called {name!r} already exists.") from None
        self.db.commit()
        return cursor.lastrowid

    def delete_playlist(self, playlist_id):
        self.db.execute("DELETE FROM playlists WHERE id = ?", (playlist_id,))
        self.db.commit()

    def add_to_playlist(self, playlist_id, song_ids):
        """Append songs to the end of a playlist, skipping ones already in it."""
        (end,) = self.db.execute(
            "SELECT COALESCE(MAX(position), -1) FROM playlist_songs WHERE playlist_id = ?", (playlist_id,)
        ).fetchone()
        for offset, song_id in enumerate(song_ids, start=1):
            self.db.execute(
                "INSERT OR IGNORE INTO playlist_songs (playlist_id, song_id, position) VALUES (?, ?, ?)",
                (playlist_id, song_id, end + offset),
            )
        self.db.commit()

    def remove_from_playlist(self, playlist_id, song_ids):
        self.db.executemany(
            "DELETE FROM playlist_songs WHERE playlist_id = ? AND song_id = ?",
            [(playlist_id, s) for s in song_ids],
        )
        self.db.commit()

    def playlist_songs(self, playlist_id, search=""):
        like = f"%{search}%"
        return self.db.execute(
            f"SELECT {SONG_COLUMNS} FROM playlist_songs ps JOIN songs s ON s.id = ps.song_id"
            " WHERE ps.playlist_id = ? AND (s.title LIKE ? OR s.artist LIKE ? OR s.album LIKE ?)"
            " ORDER BY ps.position",
            (playlist_id, like, like, like),
        ).fetchall()
