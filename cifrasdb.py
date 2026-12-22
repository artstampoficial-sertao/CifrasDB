"""CifrasDB 0.5: banco local, referências, arquivos autorizados e API."""
import argparse
from collections import Counter
import hashlib
import json
import re
import sqlite3
import time
import urllib.request
from urllib.parse import urlsplit, parse_qs, quote
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from datetime import datetime, timezone
from cifrasdb_importador import fetch, convert
from integracao import norm, sources, search_plan, import_record, version_record, external_lookup, batch_import

ROOT = Path(__file__).resolve().parent
GH = "https://api.github.com/repos/ChurchApps/WorshipCommonsContent/contents/songs/pt"
RAW = "https://raw.githubusercontent.com/ChurchApps/WorshipCommonsContent/main/"
REPO = "https://github.com/ChurchApps/WorshipCommonsContent/tree/main/"

def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))

def http_json(url):
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent":"CifrasDB/0.2"})
    with urllib.request.urlopen(request, timeout=25) as response:
        return json.load(response)

def valid_url(url):
    if not isinstance(url, str):
        raise ValueError("URL inválida")
    u = urlsplit(url)
    if u.scheme not in ("https", "http") or not u.hostname or u.username or u.password:
        raise ValueError("URL inválida")
    return url

def now():
    return datetime.now(timezone.utc).isoformat()

class DB:
    def __init__(self, file):
        self.file = str(file)
        with self.connect() as c:
            c.execute("CREATE TABLE IF NOT EXISTS songs(id TEXT PRIMARY KEY, source_url TEXT, data TEXT NOT NULL)")
    def connect(self):
        return sqlite3.connect(self.file, timeout=20)
    def add(self, records):
        inserted = updated = 0
        with self.connect() as c:
            for item in records:
                r = dict(item)
                r.pop("updated_at", None)
                if not all(isinstance(r.get(k),str) and r[k].strip() for k in ("id","title","artist","source")):
                    raise ValueError("id, title, artist e source são obrigatórios")
                if r.get("source_url"):
                    valid_url(r["source_url"])
                if r.get("embed_url"):
                    valid_url(r["embed_url"])
                    if not r["embed_url"].startswith("https://cifralize.com.br/embed/"):
                        raise ValueError("Embed não suportado")
                if r.get("full_chord"):
                    pd_ok = (r.get("storage_permission") == "source_declared_pd"
                        and r.get("source") == "WorshipCommons"
                        and r.get("language") == "English"
                        and isinstance(r.get("year"), int) and r["year"] <= 1899
                        and all(((r.get("rights") or {}).get(k) or {}).get("license") == "PD" for k in ("text", "tune", "arrangement"))
                        and str(r.get("permission_evidence", "")).startswith("https://github.com/ChurchApps/WorshipCommonsContent/blob/main/"))
                    cc_licenses = {"CC-BY-3.0":"https://creativecommons.org/licenses/by/3.0/",
                                   "CC-BY-4.0":"https://creativecommons.org/licenses/by/4.0/",
                                   "CC-BY-SA-2.0":"https://creativecommons.org/licenses/by-sa/2.0/"}
                    cc_ok = (r.get("storage_permission") == "source_declared_cc"
                        and r.get("source") == "WorshipCommons"
                        and r.get("content_license") in cc_licenses
                        and r.get("license_url") == cc_licenses[r["content_license"]]
                        and all(((r.get("rights") or {}).get(k) or {}).get("license") == r["content_license"].rsplit("-", 1)[0] for k in ("text", "tune", "arrangement"))
                        and str(r.get("permission_evidence", "")).startswith("https://github.com/ChurchApps/WorshipCommonsContent/blob/main/")
                        and str(r.get("source_url", "")).startswith("https://github.com/ChurchApps/WorshipCommonsContent/blob/main/")
                        and bool((r.get("attribution") or {}).get("text"))
                        and bool(re.search(r"\[[A-G][^\]]*\]", r["full_chord"])))
                    if (r.get("storage_permission") != "user_confirmed" and not (pd_ok or cc_ok)) or not r.get("permission_evidence"):
                        raise ValueError("Conteúdo integral exige autorização declarada e evidência")
                    if r.get("content_type") not in ("chordpro","chord_text"):
                        raise ValueError("Formato integral inválido")
                else:
                    r["full_chord"] = None
                    r["content_type"] = "metadata_reference"
                prev = c.execute("SELECT data FROM songs WHERE id=?", (r["id"],)).fetchone()
                if prev:
                    old = json.loads(prev[0])
                    if old.get("full_chord") and not r.get("full_chord"):
                        # Nunca sobrescrever arquivo autorizado com uma simples referência.
                        continue
                    old.pop("updated_at",None)
                    if old == r:
                        continue
                    updated += 1
                else:
                    inserted += 1
                r["updated_at"] = now()
                c.execute("INSERT INTO songs VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET source_url=excluded.source_url,data=excluded.data",
                    (r["id"],r.get("source_url"),json.dumps(r,ensure_ascii=False)))
        return {"inserted":inserted,"updated":updated}
    def get(self, song_id):
        with self.connect() as c:
            row=c.execute("SELECT data FROM songs WHERE id=?", (song_id,)).fetchone()
        return json.loads(row[0]) if row else None
    def versions(self, song_id):
        r=self.get(song_id)
        if not r: raise ValueError("Registro não encontrado")
        root=r.get("original_id") or r["id"]
        rows=self.records()
        return {"original":self.get(root),"versions":[x for x in rows if x.get("original_id")==root],"linked_imports":[x for x in rows if x.get("catalog_id")==root and x.get("version_kind")=="imported"]}
    def records(self,q="",artist="",genre=""):
        with self.connect() as c:
            rows = [json.loads(x[0]) for x in c.execute("SELECT data FROM songs ORDER BY id")]
        q=norm(q)
        return [r for r in rows
                if (not q or all(term in norm(r["title"]+" "+r["artist"]+" "+r["source"]+" "+str(r.get("genre") or "")+" "+str(r.get("hymn_number") or "")+" "+str(r.get("version_label") or "")+" "+str(r.get("editor") or "")) for term in q.split()))
                and (not artist or norm(r["artist"]) == norm(artist))
                and (not genre or genre.casefold() in str(r.get("genre") or "").casefold())]
    def snapshot(self,q="",artist="",genre=""):
        rows=self.records(q,artist,genre)
        return {"schema_version":"0.5","sources":sources(),"record_count":len(rows),"full_chord_count":sum(bool(r.get("full_chord")) for r in rows),"availability_counts":dict(Counter(r.get("availability","offline_full" if r.get("full_chord") else "song_reference") for r in rows)),"records":rows}

def reference(title,artist,url):
    url=valid_url(url)
    return dict(id="ref:"+hashlib.sha256(url.encode()).hexdigest()[:24],title=title,artist=artist,
        source=urlsplit(url).hostname,source_url=url,content_type="metadata_reference",
        content_license="not_verified",storage_permission="not_verified",full_chord=None)

def local_record(file, title, artist, evidence, license_name):
    file=Path(file)
    content=file.read_text(encoding="utf-8-sig")
    if not content.strip() or len(content)>500000 or not evidence.strip() or not license_name.strip():
        raise ValueError("Arquivo vazio/grande ou sem licença e evidência")
    chordpro=file.suffix.lower() in (".cho",".chordpro",".pro",".chopro")
    if chordpro and not re.search(r"\[[A-G](?:#|b)?[^\]\r\n]*\]",content):
        raise ValueError("ChordPro sem acordes detectáveis; não é uma cifra")
    if not chordpro and file.suffix.lower() != ".txt":
        raise ValueError("Formato aceito: ChordPro ou TXT cifrado")
    if not chordpro and not any(re.fullmatch(r"\s*(?:[A-G](?:#|b)?(?:m|maj|min|sus|dim|aug|add)?[0-9]*(?:/[A-G](?:#|b)?)?\s+){1,}[A-G](?:#|b)?(?:m|maj|min|sus|dim|aug|add)?[0-9]*(?:/[A-G](?:#|b)?)?\s*",line) for line in content.splitlines()):
        raise ValueError("TXT sem linha de acordes reconhecida; revise ou converta para ChordPro")
    return dict(id="local:"+hashlib.sha256((artist.casefold()+"\0"+title.casefold()+"\0"+file.name).encode()).hexdigest()[:24],
        title=title,artist=artist,source="arquivo autorizado",content_type="chordpro" if chordpro else "chord_text",
        full_chord=content,content_license=license_name,storage_permission="user_confirmed",permission_evidence=evidence)

def load_seed(db):
    for file in ("catalogo_inicial.json",):
        db.add(read_json(ROOT/file)["records"])

def sync_wc(db,limit=100):
    entries=http_json(GH)
    if not isinstance(entries,list):
        raise ValueError("Resposta inválida do GitHub")
    rows=[]
    for x in entries:
        if len(rows)>=limit: break
        p=x.get("path","")
        if x.get("type")!="dir" or not p.startswith("songs/pt/") or ".." in p.split("/"):
            continue
        time.sleep(1)
        m=http_json(RAW+quote(p,safe="/")+"/song.json")
        rows.append(dict(id="worshipcommons:"+m["id"],title=m["title"],artist=m["writer"],
            source="WorshipCommons",source_url=REPO+quote(p,safe="/"),key_reported=m.get("key"),
            language=m.get("language"),content_license=m.get("license"),rights=m.get("rights"),
            content_type="metadata_reference",storage_permission="review_required",full_chord=None))
    return db.add(rows)

class Handler(BaseHTTPRequestHandler):
    def reply(self, data, status=200):
        b=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def local_host(self):
        return self.headers.get("Host","").split(":")[0] in ("127.0.0.1","localhost")
    def do_GET(self):
        if not self.local_host(): return self.reply({"error":"Host inválido"},403)
        p=urlsplit(self.path); q=parse_qs(p.query)
        if p.path=="/":
            b=(ROOT/"painel.html").read_bytes()
            self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8"); self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
        elif p.path=="/api/sources":
            self.reply({"sources":sources()})
        elif p.path=="/api/search":
            query=q.get("q",[""])[0]; artist=q.get("artist",[""])[0]
            if len(query)>300 or len(artist)>300: return self.reply({"error":"Consulta muito longa"},400)
            result=self.server.db.snapshot(query,artist)
            result["external_search"]=search_plan(query,artist)
            result["live_external_query"]=False
            self.reply(result)
        elif p.path=="/api/external-search":
            if q.get("source",[""])[0]!="cifralize":
                return self.reply({"error":"Fonte sem conector automático; consulte /api/sources"},400)
            try:
                rows=external_lookup(q.get("q",[""])[0],q.get("artist",[""])[0])
                self.reply({"source_id":"cifralize","record_count":len(rows),"full_chord_count":0,"records":rows,"saved":False})
            except (OSError,ValueError,TypeError) as e:
                self.reply({"error":"Consulta externa indisponível","detail":str(e),"records":[]},502)
        elif p.path=="/api/versions":
            try: self.reply(self.server.db.versions(q.get("id",[""])[0]))
            except ValueError as e: self.reply({"error":str(e)},404)
        elif p.path in ("/api/songs","/api/export"):
            self.reply(self.server.db.snapshot(q.get("q",[""])[0],q.get("artist",[""])[0],q.get("genre",[""])[0]))
        else:
            self.reply({"error":"Não encontrado"},404)
    def do_POST(self):
        if not self.local_host(): return self.reply({"error":"Host inválido"},403)
        # O painel é local e não habilita CORS; rejeita origens externas.
        if self.headers.get("Origin") not in (None, "http://"+self.headers.get("Host","")):
            return self.reply({"error":"Origem inválida"},403)
        try:
            if self.path not in ("/api/references","/api/imports","/api/versions","/api/import-batch","/api/import-chordpro"): return self.reply({"error":"Não encontrado"},404)
            if self.headers.get_content_type()!="application/json": raise ValueError("Use JSON")
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=2_100_000: raise ValueError("Tamanho inválido")
            d=json.loads(self.rfile.read(n))
            if self.path in ("/api/import-batch","/api/import-chordpro"):
                result=batch_import(self.server.db,d,from_chordpro=self.path=="/api/import-chordpro")
                return self.reply(result,201 if result.get("inserted") else 200)
            if self.path=="/api/imports": r=import_record(self.server.db,d)
            elif self.path=="/api/versions": r=version_record(self.server.db,d)
            else: r=reference(d["title"],d["artist"],d["url"])
            receipt=self.server.db.add([r])
            self.reply({"id":r["id"],"record":self.server.db.get(r["id"]),**receipt},201 if receipt["inserted"] else 200)
        except (ValueError,KeyError,TypeError) as e:
            self.reply({"error":str(e)},400)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",default=str(ROOT/"cifras.sqlite3"))
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("init")
    snap=sub.add_parser("import-json");snap.add_argument("file")
    exp=sub.add_parser("export");exp.add_argument("file")
    s=sub.add_parser("serve");s.add_argument("--port",type=int,default=8765)
    imp=sub.add_parser("import-files");imp.add_argument("manifest")
    ref=sub.add_parser("add-url");ref.add_argument("url");ref.add_argument("title");ref.add_argument("artist")
    wc=sub.add_parser("sync-worship");wc.add_argument("--limit",type=int,choices=range(1,101),default=100)
    cf=sub.add_parser("sync-cifralize");cf.add_argument("artist")
    batch=sub.add_parser("sync-artists");batch.add_argument("artists",nargs="+")
    a=p.parse_args();db=DB(a.db)
    if a.cmd=="init":
        load_seed(db); print(db.snapshot()["record_count"],"registros no banco;",db.snapshot()["full_chord_count"],"cifras armazenadas")
    elif a.cmd=="import-json": print(db.add(read_json(a.file)["records"]))
    elif a.cmd=="export":
        Path(a.file).write_text(json.dumps(db.snapshot(),ensure_ascii=False,indent=2),encoding="utf-8")
    elif a.cmd=="add-url": print(db.add([reference(a.title,a.artist,a.url)]))
    elif a.cmd=="import-files":
        manifest=Path(a.manifest).resolve()
        data=read_json(manifest)
        rows=[local_record(manifest.parent/x["file"],x["title"],x["artist"],x["permission_evidence"],x["license"]) for x in data]
        print(db.add(rows))
    elif a.cmd=="sync-worship": print(sync_wc(db,a.limit))
    elif a.cmd=="sync-cifralize": print(db.add(convert(fetch(a.artist),a.artist,100)["records"]))
    elif a.cmd=="sync-artists":
        for artist in a.artists:
            try:
                print(artist, db.add(convert(fetch(artist),artist,100)["records"]))
            except (OSError,ValueError) as e:
                print(artist, "Falha:", e)
            time.sleep(1)
    else:
        server=ThreadingHTTPServer(("127.0.0.1",a.port),Handler); server.db=db
        print(f"Painel em http://127.0.0.1:{a.port}",flush=True)
        server.serve_forever()

if __name__=="__main__":
    main()
