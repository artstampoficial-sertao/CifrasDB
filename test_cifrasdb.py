import json, tempfile, unittest
from pathlib import Path
from cifrasdb import DB, load_seed, local_record, reference

class TestBank(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.db=DB(self.root/"db.sqlite")
    def tearDown(self):
        self.tmp.cleanup()
    def test_seed_and_dedup(self):
        load_seed(self.db);load_seed(self.db)
        self.assertEqual(self.db.snapshot()["record_count"],5722)
        self.assertEqual(self.db.snapshot()["full_chord_count"],16)
        self.assertEqual(self.db.snapshot(artist="Fernandinho")["record_count"],136)
        self.assertEqual(self.db.snapshot(artist="Aline Barros")["record_count"],161)
        self.assertEqual(self.db.snapshot(artist="Cassiane")["record_count"],140)
        self.assertEqual(self.db.snapshot(genre="Gospel")["record_count"],5722)
    def test_url(self):
        r=reference("Exemplo","Autor","https://example.org/music")
        self.assertEqual(self.db.add([r])["inserted"],1)
        self.assertEqual(self.db.add([r])["inserted"],0)
        with self.assertRaises(ValueError):reference("Exemplo","Autor","javascript:alert(1)")
    def test_authorized_chordpro(self):
        f=self.root/"test.cho";f.write_text("{title: Teste}\n[C]Teste [G]original\n",encoding="utf-8")
        r=local_record(f,"Teste","Autor teste","Composição original para teste","Autoral")
        self.db.add([r]);self.assertEqual(self.db.snapshot()["full_chord_count"],1)
        with self.assertRaises(ValueError):local_record(f,"Teste","Autor teste","","Autoral")
    def test_reject_lyrics_only(self):
        f=self.root/"test.cho";f.write_text("Apenas texto",encoding="utf-8")
        with self.assertRaises(ValueError):local_record(f,"Teste","Autor","Permissão","Autoral")
    def test_reject_unconfirmed(self):
        r=reference("Teste","Autor","https://example.org")
        r["full_chord"]="[C]teste"
        with self.assertRaises(ValueError):self.db.add([r])

if __name__=="__main__":unittest.main()
