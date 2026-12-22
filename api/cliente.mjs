// CifrasDB - cliente de consulta; não grava nem extrai conteúdo externo.
export const INDEX_URL = "https://raw.githubusercontent.com/artstampoficial-sertao/CifrasDB/main/api/manifest.json";
const norm = s => String(s||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().trim();
async function json(url, fetcher) {
  const res = await fetcher(url);
  if (!res.ok) throw new Error("CifrasDB: HTTP "+res.status);
  return res.json();
}
export async function loadIndex(fetcher=fetch) { return json(INDEX_URL,fetcher); }
export async function searchSongs(query="",artist="",fetcher=fetch) {
  const index=await loadIndex(fetcher);
  let data;
  if (artist) {
    let matches=index.artists.filter(a=>norm(a.artist)===norm(artist)||a.slug===norm(artist));
    if (!matches.length) matches=index.artists.filter(a=>norm(a.artist).includes(norm(artist)));
    if(!matches.length) return [];
    const pages=await Promise.all(matches.map(a=>json(a.url,fetcher)));
    data=pages.flatMap(p=>p.records);
  } else data=(await json(index.catalog_url,fetcher)).records;
  const terms=norm(query).split(/\s+/).filter(Boolean);
  return data.filter(r=>terms.every(t=>norm([r.title,r.artist,r.hymn_number,r.genre].join(" ")).includes(t)));
}

export async function loadFullChords(fetcher=fetch) {
  const index=await loadIndex(fetcher);
  return (await json(index.full_chords_url,fetcher)).records.filter(r=>r.availability==='offline_full' && typeof r.full_chord==='string' && r.full_chord.trim());
}
