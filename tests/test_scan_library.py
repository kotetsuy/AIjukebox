import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from common import connect_db
from dj_prompt import find_tracks
from enrich_mb import SELECT_ALL
from scan_library import katakana, scan


class ScanTests(unittest.TestCase):
    def test_mixed_text(self):
        self.assertEqual(katakana("夏のＬＯＶＥ☆Song 2026"), "夏のラブ☆ソング 2026")
        self.assertEqual(katakana("Don’t Stop"), "ドント ストップ")
        self.assertEqual(katakana("B'z"), "ビーズ")
        self.assertEqual(katakana("DJ / Björk / Qxzzy"), "ディージェイ / Björk / Qxzzy")

    @patch("scan_library.mutagen.File")
    def test_rescan_and_original_search(self, audio):
        audio.return_value = SimpleNamespace(
            tags={"artist": ["The Beatles"], "album": ["Love"], "genre": ["Rock"],
                  "composer": ["Alice"], "date": ["2003"]},
            info=SimpleNamespace(length=180),
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "Hello World.mp3"
            path.touch()
            db = root / "library.db"
            conn = connect_db(db)
            self.addCleanup(conn.close)
            for _ in range(2):
                self.assertEqual(scan(conn, root, {".mp3"}), (1, []))
                row, = find_tracks(conn, "Hello", False)
                self.assertEqual(row["title"], "ハロー ワールド")
                self.assertEqual(row["artist"], "ザ ビートルズ")
                self.assertEqual(row["album"], "ラブ")
                self.assertEqual(row["genre"], "ロック")
                self.assertEqual(row["composer"], "アリス")
                self.assertEqual(row["release_date"], "2003")
                self.assertEqual(len(find_tracks(conn, "ビートルズ", False)), 1)
                original = conn.execute(SELECT_ALL).fetchone()
                self.assertEqual(original["title"], path.stem)
                self.assertEqual(original["artist"], "The Beatles")
                conn.execute("UPDATE tracks SET mbid = 'keep' WHERE mbid IS NULL")
            self.assertEqual(row["mbid"], "keep")

    def test_existing_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "library.db"
            old = sqlite3.connect(db)
            old.execute("CREATE TABLE tracks(filepath, title, artist, duration_sec, enrichment_source)")
            old.execute("INSERT INTO tracks(title) VALUES ('Hello')")
            old.commit()
            old.close()
            conn = connect_db(db)
            self.assertEqual(conn.execute(SELECT_ALL).fetchone()["title"], "Hello")
            conn.close()
