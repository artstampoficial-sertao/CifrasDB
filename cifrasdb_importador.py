"""CifrasDB: importa metadados da API documentada do Cifralize, não letras."""
import argparse
import json
import unicodedata
import urllib.request
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://cifralize.com.br"

def norm(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())

def link(path, prefix):
    if not isinstance(path, str) or not path.startswith(prefix) or path.startswith("//"):
        raise ValueError("Caminho inesperado")
    parsed = urllib.parse.urlsplit(BASE + path)
    if parsed.netloc != "cifralize.com.br" or parsed.fragment or parsed.query:
        raise ValueError("URL inesperada")
    if any(part in ("..", ".") for part in parsed.path.split("/")):
        raise ValueError("Caminho inválido")
    return parsed.geturl()

def fetch(artist):
    url = BASE + "/search?" + urllib.parse.urlencode({"q": artist, "format":"json"})
    req = urllib.request.Request(url, headers={"Accept":"application/json", "User-Agent":"CifrasDB/0.1 (metadata integration)"})
    with urllib.request.urlopen(req, timeout=20) as response:
        if response.geturl().split("?")[0] != BASE + "/search":
            raise ValueError("Redirecionamento inesperado")
        if response.headers.get_content_type() != "application/json":
            raise ValueError("Resposta não JSON")
        raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("Resposta muito grande")
        return json.loads(raw)

def convert(data, artist, limit):
    if not isinstance(data, dict) or not isinstance(data.get("songs"), list):
        raise ValueError("Formato da API não reconhecido")
    artists = data.get("artists", [])
    exact = [x for x in artists if isinstance(x, dict) and norm(str(x.get("name",""))) == norm(artist)]
    count = exact[0].get("song_count") if len(exact) == 1 else None
    records = {}
    for song in data["songs"]:
        if not isinstance(song, dict) or norm(str(song.get("artist_name",""))) != norm(artist):
            continue
        title = song.get("title")
        if not isinstance(title, str) or not title.strip():
            continue
        try:
            url = link(song.get("url"), "/")
            embed = link(song.get("embed_url"), "/embed/")
            if embed != BASE + "/embed" + urllib.parse.urlsplit(url).path:
                continue
        except ValueError:
            continue
        records[url] = {
            "id": "cifralize:" + urllib.parse.urlsplit(url).path.strip("/"),
            "artist": song["artist_name"], "title": title,
            "key_reported": song.get("key"), "bpm": song.get("bpm"),
            "genre": song.get("genre"), "source": "Cifralize",
            "source_url": url, "embed_url": embed, "content_type":"metadata_reference",
            "full_chord": None, "content_license": "not_verified",
            "storage_permission": "not_verified"
        }
        if len(records) >= limit:
            break
    return {"schema_version":"0.1", "artist":artist, "requested_limit":limit,
            "source_reported_artist_count":count, "search_returned_count":len(data["songs"]),
            "record_count":len(records), "full_chord_count":0, "records":list(records.values())}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artist", default="Fernandinho")
    p.add_argument("--limit", type=int, default=100, choices=range(1,101), metavar="1..100")
    p.add_argument("--input", type=Path, help="JSON local com formato da resposta da busca; alternativa offline")
    p.add_argument("--out", type=Path, default=Path("cifrasdb.json"))
    a = p.parse_args()
    try:
        data = json.loads(a.input.read_text(encoding="utf-8")) if a.input else fetch(a.artist)
        result = convert(data, a.artist, a.limit)
        result["generated_at"] = datetime.now(timezone.utc).isoformat()
        result["input_mode"] = "local_json" if a.input else "live_api"
        temp = a.out.with_suffix(a.out.suffix + ".tmp")
        temp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temp.replace(a.out)
        print(f"{result['record_count']} referências; 0 cifras completas. Arquivo: {a.out}")
        if result["source_reported_artist_count"] != result["record_count"]:
            print("A busca não é necessariamente exaustiva; paginação não confirmada.")
    except (OSError, ValueError) as exc:
        p.exit(1, f"Falha: {exc}\n")

if __name__ == "__main__":
    main()
