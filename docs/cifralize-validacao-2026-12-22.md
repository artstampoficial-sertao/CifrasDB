# Cifralize — validação de 22/12/2026

Fonte oficial: https://cifralize.com.br/docs . Catálogo informado: 14.084 cifras, 711 artistas; classificação Gospel/Religioso: 10.097 (inclui católicas e versões). Não equivale a 10.097 composições únicas.

## Teste ao vivo
GET /search?q=...&format=json respondeu HTTP 200. O corpo contém songs, artists, playlists; as músicas incluem title, artist_name, key, url, embed_url, mas não o texto integral. A busca com Origin externo não apresentou Access-Control-Allow-Origin. A função existente external_lookup('Galileu','Fernandinho') retornou um registro song_link e full_chord ausente.

Amostra: 8 páginas embed HTTP 200. Foram identificados elementos de acordes no HTML, sem copiar letra ou cifra.
| Música | Artista | Elementos de acordes |
|---|---|---:|
| Galileu | Fernandinho | 123 |
| Lugar Secreto | Gabriela Rocha | 15 |
| Preciso de Ti | Diante do Trono | 160 |
| Raridade | Anderson Freire | 144 |
| Com Muito Louvor | Cassiane | 88 |
| Alvo Mais Que a Neve | Harpa Cristã | 115 |
| A Casa É Sua | Casa Worship | 115 |
| Sonda-Me Usa-Me | Aline Barros | 178 |

Todos os embeds testados retornaram X-Frame-Options: SAMEORIGIN. Não há autorização de reprodução em massa demonstrada; não contornar a política de frames. Contagens de elementos não garantem completude, precisão musical nem ausência de duplicatas. Cifralize divulga offline no próprio PWA (https://cifralize.com.br/offline), não exportação autorizada do catálogo.

## Próxima decisão
Solicitar ao responsável: (1) endpoint/licença de catálogo ou exportação integral em ChordPro/JSON, com atualizações; (2) condições de uso multiusuário e offline; (3) permissão de iframe para os domínios do aplicativo e CORS ou backend autorizado. Até lá, busca no servidor com abertura de página original fora do iframe é a integração confirmada. Nenhum índice existente alterado; nenhuma cifra nova armazenada.
