"""Tests for the library: python -m unittest -v"""

import os
import tempfile
import unittest
import wave

from library import Library


def make_wav(path, seconds=1):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\x00\x00" * 8000 * seconds)


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.music = os.path.join(self.dir.name, "music")
        os.makedirs(os.path.join(self.music, "sub"))
        make_wav(os.path.join(self.music, "Alpha.wav"))
        make_wav(os.path.join(self.music, "sub", "Beta.wav"), seconds=2)
        open(os.path.join(self.music, "notes.txt"), "w").close()
        self.lib = Library(os.path.join(self.dir.name, "library.db"))

    def tearDown(self):
        self.lib.close()
        self.dir.cleanup()

    def test_scan_finds_audio_recursively_and_is_repeatable(self):
        self.assertEqual(self.lib.scan(self.music), 2)
        self.assertEqual(self.lib.scan(self.music), 2)  # rescanning does not duplicate
        songs = self.lib.songs()
        self.assertEqual([s["title"] for s in songs], ["Alpha", "Beta"])  # untagged: file name
        self.assertAlmostEqual(songs[1]["duration"], 2, places=1)

    def test_search(self):
        self.lib.scan(self.music)
        self.assertEqual([s["title"] for s in self.lib.songs("bet")], ["Beta"])

    def test_playlists_keep_order_and_skip_duplicates(self):
        self.lib.scan(self.music)
        alpha, beta = (s["id"] for s in self.lib.songs())
        pid = self.lib.create_playlist("Road trip")
        self.lib.add_to_playlist(pid, [beta, alpha])
        self.lib.add_to_playlist(pid, [beta])
        self.assertEqual([s["title"] for s in self.lib.playlist_songs(pid)], ["Beta", "Alpha"])
        self.lib.remove_from_playlist(pid, [beta])
        self.assertEqual([s["title"] for s in self.lib.playlist_songs(pid)], ["Alpha"])

    def test_playlist_names(self):
        self.lib.create_playlist("Chill")
        with self.assertRaises(ValueError):
            self.lib.create_playlist("Chill")
        with self.assertRaises(ValueError):
            self.lib.create_playlist("   ")

    def test_delete_playlist_and_missing_files(self):
        self.lib.scan(self.music)
        pid = self.lib.create_playlist("Mix")
        self.lib.add_to_playlist(pid, [s["id"] for s in self.lib.songs()])
        os.remove(os.path.join(self.music, "Alpha.wav"))
        self.assertEqual(self.lib.remove_missing(), 1)
        self.assertEqual([s["title"] for s in self.lib.playlist_songs(pid)], ["Beta"])
        self.lib.delete_playlist(pid)
        self.assertEqual(self.lib.playlists(), [])
        self.assertEqual(len(self.lib.songs()), 1)  # songs stay in the library


if __name__ == "__main__":
    unittest.main()
