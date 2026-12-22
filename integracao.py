"""Registro de fontes, pesquisa local e versões pessoais. Não coleta letras."""
import hashlib, re, unicodedata, json
from pathlib import Path
from urllib.parse import urlencode
ROOT=Path(__file__).resolve().parent

def norm(s):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD",str(s)).casefold() if not unicodedata.combining(c)).split())

def sources():
    return json.loads((ROOT/"fontes.json").read_text(encoding="utf-8"))

def search_plan(query, artist=""):
    search=" ".join(x for x in (query.strip(),artist.strip()) if x)
    items=[]
    for src in sources():
        s=dict(src)
        s["query"]=search
        if s["search_mode"]=="experimental_json":
            s["lookup_url"]=s["search_endpoint"]+"?"+urlencode({"q":search,**s["fixed_parameters"]})
        elif s.get("url"):
            s["lookup_url"]=s["url"]
        items.append(s)
    return items

def required(d,k,maxlen=300):
    v=d.get(k)
    if not isinstance(v,str) or not v.strip() or len(v)>maxlen: raise ValueError("Campo inválido: "+k)
    return v.strip()

def validate_chord(d):
    content=required(d,"full_chord",500000)
    fmt=required(d,"content_type",40)
    pat=r"[A-G](?:#|b)?(?:maj|min|m|sus|dim|aug|add)?[0-9]*(?:/[A-G](?:#|b)?)?"
    if fmt=="chordpro":
        ok=bool(re.search(r"\["+pat+r"\]",content))
    elif fmt=="chord_text":
        ok=any(re.fullmatch(r"\s*"+pat+r"(?:\s+"+pat+r")+\s*",line) for line in content.splitlines())
    else:
        raise ValueError("Use chordpro ou chord_text")
    if not ok: raise ValueError("Nenhum acorde reconhecido; não é uma cifra validada")
    return content,fmt

def digest(*parts):
    return hashlib.sha256(json.dumps(parts,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()[:32]

def import_record(db,d):
    from cifrasdb import reference,valid_url
    if not isinstance(d,dict): raise ValueError("Envie um objeto JSON")
    title=required(d,"title");artist=required(d,"artist")
    source_id=d.get("source_id","local")
    src=next((x for x in sources() if x["id"]==source_id),None)
    if not src: raise ValueError("Fonte desconhecida")
    kind=d.get("kind")
    url=d.get("source_url")
    if url: valid_url(url)
    parent=d.get("original_id")
    if parent:
        orig=db.get(parent)
        if not orig or norm(orig["title"])!=norm(title) or norm(orig["artist"])!=norm(artist):
            raise ValueError("original_id não corresponde ao artista/título")
        parent=orig.get("original_id") or orig["id"]
    if kind=="reference":
        if not url: raise ValueError("Referência exige URL")
        r=reference(title,artist,url)
        r["id"]="ref:"+digest(norm(title),norm(artist),url)
        r.update(source=src["name"],source_id=source_id,availability="song_reference")
    elif kind=="authorized_chord":
        if d.get("permission_confirmed") is not True:
            raise ValueError("Confirme a autorização para armazenamento")
        content,fmt=validate_chord(d)
        evidence=required(d,"permission_evidence",4000)
        license_name=required(d,"content_license",300)
        r=dict(id="import:"+digest(norm(title),norm(artist),content,source_id,url,parent),title=title,artist=artist,
            source=src["name"],source_id=source_id,source_url=url,content_type=fmt,full_chord=content,
            storage_permission="user_confirmed",permission_evidence=evidence,content_license=license_name,availability="offline_full",
            genre="Gospel/Religioso",version_kind="imported",visibility="private")
    else:
        raise ValueError("kind deve ser reference ou authorized_chord")
    if parent: r["catalog_id"]=parent
    return r

def version_record(db,d):
    if not isinstance(d,dict): raise ValueError("Envie um objeto JSON")
    parent=required(d,"parent_id")
    base=db.get(parent)
    if not base or not base.get("full_chord"):
        raise ValueError("A versão deve partir de uma cifra completa armazenada")
    if d.get("permission_confirmed") is not True:
        raise ValueError("Confirme que tem autorização para editar e armazenar a versão")
    content,fmt=validate_chord(d)
    label=required(d,"version_label",120)
    editor=required(d,"editor",120)
    evidence=required(d,"permission_evidence",4000)
    root=base.get("original_id") or base["id"]
    original=db.get(root)
    if not original: raise ValueError("Registro de origem não encontrado")
    return dict(id="version:"+digest(parent,label,editor,content,fmt),title=base["title"],artist=base["artist"],
        source="Versão pessoal",source_id="local",source_url=base.get("source_url"),genre=base.get("genre"),
        original_id=root,parent_id=parent,catalog_id=base.get("catalog_id"),version_kind="personal_edit",version_label=label,editor=editor,
        visibility="private",full_chord=content,content_type=fmt,content_license=base.get("content_license"),
        storage_permission="user_confirmed",permission_evidence=evidence,availability="offline_full")

def external_lookup(query, artist="", fetcher=None):
    """Single opt-in lookup to the experimental metadata endpoint."""
    from cifrasdb_importador import fetch,convert
    query=required({"q":query},"q")
    if len(artist)>300: raise ValueError("Artista muito longo")
    data=(fetcher or fetch)(query)
    if not isinstance(data,dict) or not isinstance(data.get("songs"),list):
        raise ValueError("Formato externo não reconhecido")
    names=sorted({x.get("artist_name") for x in data["songs"] if isinstance(x,dict) and isinstance(x.get("artist_name"),str) and (not artist or norm(x["artist_name"])==norm(artist))})
    rows=[]
    for name in names:
        for r in convert(data,name,100)["records"]:
            if all(term in norm(r["title"]+" "+r["artist"]) for term in norm(query).split()):
                r.update(availability="song_link",source_id="cifralize")
                rows.append(r)
                if len(rows)>=100: return rows
    return rows

def chordpro_items(d):
    """Split a user's authorized multi-song ChordPro file by title directives."""
    text=required(d,"chordpro",1_500_000)
    hits=list(re.finditer(r"(?im)^\s*\{(?:title|t)\s*:\s*([^}\r\n]+)\}\s*$",text))
    if not hits or len(hits)>100:
        raise ValueError("ChordPro deve ter de 1 a 100 títulos explícitos")
    if text[:hits[0].start()].strip():
        raise ValueError("Conteúdo antes do primeiro título; revise o arquivo")
    items=[]
    for i,hit in enumerate(hits):
        block=text[hit.start():hits[i+1].start() if i+1<len(hits) else len(text)].strip()
        artist=re.search(r"(?im)^\s*\{(?:artist|a)\s*:\s*([^}\r\n]+)\}\s*$",block)
        items.append(dict(kind="authorized_chord",title=hit.group(1).strip(),
            artist=artist.group(1).strip() if artist else d.get("artist"),source_id=d.get("source_id","local"),
            content_type="chordpro",full_chord=block,content_license=d.get("content_license"),
            permission_confirmed=d.get("permission_confirmed"),permission_evidence=d.get("permission_evidence")))
    return items

def batch_import(db,d,from_chordpro=False):
    """Validate the entire batch before committing; preview is the default."""
    if not isinstance(d,dict): raise ValueError("Envie um objeto JSON")
    items=chordpro_items(d) if from_chordpro else d.get("items")
    if not isinstance(items,list) or not 1<=len(items)<=100: raise ValueError("Envie 1 a 100 itens")
    unique={}
    for i,item in enumerate(items,1):
        try: r=import_record(db,item)
        except (ValueError,TypeError,KeyError) as e: raise ValueError(f"Item {i}: {e}") from e
        unique[r["id"]]=r
    rows=list(unique.values())
    preview=[{"id":r["id"],"title":r["title"],"artist":r["artist"],"already_exists":db.get(r["id"]) is not None,"availability":r["availability"]} for r in rows]
    result={"saved":False,"received":len(items),"unique":len(rows),"duplicates_in_batch":len(items)-len(rows),"preview":preview}
    if d.get("commit") is True:
        result.update(db.add(rows),saved=True)
    return result
