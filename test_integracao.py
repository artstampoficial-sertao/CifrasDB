import json,tempfile,threading,unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from urllib.parse import urlencode
from unittest.mock import patch
from cifrasdb import DB,Handler,load_seed
from integracao import external_lookup

class TestIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=DB(Path(self.tmp.name)/"db.sqlite")
        load_seed(self.db)
        self.srv=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        self.srv.db=self.db
        self.thread=threading.Thread(target=self.srv.serve_forever,daemon=True);self.thread.start()
        self.url="http://127.0.0.1:"+str(self.srv.server_port)
    def tearDown(self):
        self.srv.shutdown();self.srv.server_close();self.thread.join();self.tmp.cleanup()
    def get(self,path):
        with urlopen(self.url+path) as r: return json.load(r)
    def post(self,path,d):
        req=Request(self.url+path,data=json.dumps(d).encode(),headers={"Content-Type":"application/json"})
        with urlopen(req) as r:return json.load(r)
    def base(self):
        return {"kind":"authorized_chord","title":"Louvor de teste original","artist":"Autor Teste",
                "source_id":"local","full_chord":"[C]Verso de teste [G]original","content_type":"chordpro",
                "permission_confirmed":True,"permission_evidence":"Texto e acordes fictícios para teste","content_license":"Autoral"}
    def test_registry_search(self):
        self.assertEqual(len(self.get("/api/sources")["sources"]),7)
        s=self.get("/api/search?"+urlencode({"q":"Harpa Crista"}))
        self.assertEqual(s["record_count"],640)
        self.assertEqual(len(s["external_search"]),7)
        self.assertFalse(s["live_external_query"])
        self.assertEqual(self.get("/api/export")["record_count"],5722)
    def test_import_versions(self):
        d=self.base(); original=self.post("/api/imports",d)
        self.assertEqual(self.post("/api/imports",d)["inserted"],0)
        v={"parent_id":original["id"],"version_label":"Minha versão","editor":"Mateus",
           "full_chord":"[Am]Verso de teste [G]original","content_type":"chordpro",
           "permission_confirmed":True,"permission_evidence":"Autor da cifra de teste autorizou alteração"}
        first=self.post("/api/versions",v)
        self.assertNotEqual(original["id"],first["id"])
        self.assertEqual(self.post("/api/versions",v)["inserted"],0)
        second=self.post("/api/versions",{**v,"parent_id":first["id"],"full_chord":"[D]Verso de teste [G]original"})
        group=self.get("/api/versions?"+urlencode({"id":second["id"]}))
        self.assertEqual(group["original"]["full_chord"],d["full_chord"])
        self.assertEqual(len(group["versions"]),2)
        self.assertEqual(second["record"]["parent_id"],first["id"])
        self.assertEqual(second["record"]["original_id"],original["id"])
        self.assertEqual(self.get("/api/export")["record_count"],5725)
    def test_catalog_link_not_original(self):
        r=self.post("/api/imports",{"kind":"reference","title":"Louvor de teste original","artist":"Autor Teste","source_url":"https://example.org/song"})
        original=self.post("/api/imports",{**self.base(),"original_id":r["id"]})
        v=self.post("/api/versions",{"parent_id":original["id"],"version_label":"Minha versão","editor":"Músico","full_chord":"[D]Teste [G]original","content_type":"chordpro","permission_confirmed":True,"permission_evidence":"Autoral"})
        group=self.get("/api/versions?"+urlencode({"id":v["id"]}))
        self.assertEqual(group["original"]["id"],original["id"])
        self.assertEqual(group["original"]["catalog_id"],r["id"])
        self.assertEqual(len(group["versions"]),1)
        self.assertEqual(len(self.get("/api/versions?"+urlencode({"id":r["id"]}))["linked_imports"]),1)
    def test_no_permission(self):
        with self.assertRaises(HTTPError) as e:self.post("/api/imports",{**self.base(),"permission_confirmed":False})
        self.assertEqual(e.exception.code,400)
        with self.assertRaises(HTTPError) as e:self.post("/api/imports",{**self.base(),"full_chord":"Apenas texto"})
        self.assertEqual(e.exception.code,400)
    def test_reference_updates(self):
        r=self.post("/api/imports",{"kind":"reference","title":"Exemplo","artist":"Autor Teste","source_id":"cifralize","source_url":"https://example.org/song"})
        self.assertFalse(r["record"]["full_chord"])
        with self.assertRaises(HTTPError) as e:self.post("/api/versions",{"parent_id":r["id"]})
        self.assertEqual(e.exception.code,400)
    def test_external_fixture(self):
        fixture={"songs":[{"title":"Louvor de teste","artist_name":"Autor Teste","url":"/autor-teste/louvor","embed_url":"/embed/autor-teste/louvor"}]}
        with patch("cifrasdb_importador.fetch",return_value=fixture):
            r=self.get("/api/external-search?"+urlencode({"source":"cifralize","q":"Louvor","artist":"Autor Teste"}))
        self.assertEqual(r["record_count"],1);self.assertFalse(r["saved"])
        self.assertEqual(self.db.snapshot()["record_count"],5722)
    def test_batch_preview_and_atomic_commit(self):
        one=self.base(); two={**one,"title":"Outro louvor de teste"}
        preview=self.post("/api/import-batch",{"items":[one,two,one]})
        self.assertFalse(preview["saved"])
        self.assertEqual(preview["duplicates_in_batch"],1)
        self.assertEqual(self.db.snapshot()["record_count"],5722)
        with self.assertRaises(HTTPError):
            self.post("/api/import-batch",{"items":[one,{**two,"permission_confirmed":False}],"commit":True})
        self.assertEqual(self.db.snapshot()["record_count"],5722)
        saved=self.post("/api/import-batch",{"items":[one,two],"commit":True})
        self.assertEqual(saved["inserted"],2)
        self.assertEqual(self.post("/api/import-batch",{"items":[one,two],"commit":True})["inserted"],0)
    def test_chordpro_file(self):
        d={"chordpro":"{title: Exemplo A}\n{artist: Autor A}\n[C]Teste [G]fim\n{title: Exemplo B}\n{artist: Autor B}\n[D]Teste [A]fim",
           "permission_confirmed":True,"permission_evidence":"Fictício teste autorizado","content_license":"Autoral"}
        a=self.post("/api/import-chordpro",d)
        self.assertEqual(a["unique"],2)
        self.assertFalse(a["saved"])
        r=self.post("/api/import-chordpro",{**d,"commit":True})
        self.assertEqual(r["inserted"],2)
        self.assertEqual(self.get("/api/export")["full_chord_count"],18)
if __name__=="__main__":unittest.main()
