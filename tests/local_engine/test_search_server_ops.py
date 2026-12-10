import tempfile
import unittest
from pathlib import Path
from services.search_engine.engine import Engine
from services.search_engine.maintenance import backup,purge

class OpsTests(unittest.TestCase):
    def test_durable_backup_and_purge(self):
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"index.sqlite"
            copy=Path(work)/"backup.sqlite"
            e=Engine(path)
            e.enqueue("https://example.org/")
            def fetch(url):
                if url.endswith("robots.txt"):return 404,"text/plain",b""
                return 200,"text/html",b"<title>Search</title><p>public evidence</p>"
            e.crawl(1,0,transport=fetch,sleep=lambda _:None)
            sid=e.search("evidence")[0]["id"]
            e.close()
            backup(path,copy)
            restored=Engine(copy,readonly=True)
            self.assertEqual(restored.read(sid)["excerpt"],"public evidence")
            restored.close()
            with self.assertRaises(ValueError):backup(path,copy)
            purge(path,"https://example.org/")
            e=Engine(path)
            try:
                self.assertEqual(e.search("evidence"),[])
                self.assertFalse(e.enqueue("https://example.org/"))
                with self.assertRaises(ValueError):e.read(sid)
                self.assertEqual(e.db.execute("SELECT count(*) FROM snapshots").fetchone()[0],0)
            finally:e.close()
