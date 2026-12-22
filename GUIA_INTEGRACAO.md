# CifrasDB 0.5 — integração de aplicações e versões pessoais

A edição 0.6.0 tem 5.706 referências e 16 cifras completas licenciadas (em inglês). As 11 cifras da edição privada anterior continuam não publicadas.

## Inicialização (Python 3, sem dependências externas)
```sh
python cifrasdb.py init
python cifrasdb.py serve
```
Servidor local em 127.0.0.1:8765. Não expor diretamente à Internet. O cliente pode consumir HTTP JSON; para acesso entre celular/tablet e sincronização remota, é preciso hospedagem, HTTPS, identidade de usuário, autenticação/autorização, backups, regras CORS e controle de acesso por registro. "visibility": "private" é uma intenção de classificação e NÃO uma barreira de segurança implementada. Os nomes de editores são declarações do cliente, não identidades autenticadas.

## API
| Método e rota | Finalidade |
|---|---|
| GET /api/sources | Registro de seis fontes, tipo de integração e limites |
| GET /api/search?q=...&artist=... | Busca local sem distinção de acentos + plano de pesquisa externa |
| GET /api/external-search?source=cifralize&q=...&artist=... | Pesquisa opt-in experimental via endpoint JSON; só referências, sem salvamento automático |
| POST /api/imports | Enviar referência ou cifra autorizada; retorno com ID |
| POST /api/versions | Criar uma versão pessoal sem sobrescrever a origem |
| GET /api/versions?id=... | Resolver a origem, versões derivadas e importações vinculadas |
| GET /api/export | Exportação completa JSON, incluindo o cadastro de fontes |
| GET /api/songs | Consulta da V0.4 preservada |

A aplicação deve buscar localmente primeiro. Se só houver referência ou não houver resultado, mostrar a lista `external_search` e permitir abrir a fonte com a consulta sugerida. O único adaptador remoto experimental é Cifralize; outras fontes oferecem links de consulta. Não confundir link com cifra completa. Sem promessa de disponibilidade de API nem de licença. Não há coleta automática do Cifra Club. O conector experimental foi testado com fixture, não com resposta externa ao vivo nesta versão.

### Registrar uma referência
POST /api/imports:
```json
{"kind":"reference","title":"Louvor de teste","artist":"Autor fictício","source_id":"cifralize","source_url":"https://example.org/registro"}
```

### Registrar uma cifra completa autorizada
POST /api/imports:
```json
{"kind":"authorized_chord","title":"Louvor de teste","artist":"Autor fictício","source_id":"local","content_type":"chordpro","full_chord":"[C]Texto original de teste [G]final","content_license":"Autoral","permission_confirmed":true,"permission_evidence":"Declaração de autoria do titular"}
```
Se o catálogo local já tem referência da mesma música, inclua `original_id` com seu ID. A importação preserva a referência e armazena seu vínculo como `catalog_id`, sem apagar nem trocar a referência. O campo de autorização é declaração do usuário e não verificação de direitos pelo servidor. A versão original disponível no banco será a cifra integral importada.

### Salvar alteração pessoal
POST /api/versions:
```json
{
  "parent_id":"ID_DA_CIFRA_IMPORTADA",
  "version_label":"Minha versão – teclado",
  "editor":"Meu nome",
  "content_type":"chordpro",
  "full_chord":"[Am]Texto original de teste [G]final",
  "permission_confirmed":true,
  "permission_evidence":"Autorizei a alteração da minha composição"
}
```
O servidor deriva título e artista do registro pai, gera novo ID, guarda `original_id`, `parent_id`, `version_label`, `editor`, `visibility`, `updated_at` e conteúdo. Reenviar exatamente a mesma edição retorna o mesmo ID. Enviar edição diferente preserva a anterior. É possível derivar uma versão da outra. GET /api/versions agrupa a origem integral e as versões pessoais; a referência catalogada pode ser consultada por `catalog_id`.
O conteúdo precisa ser ChordPro ou TXT cifrado com acordes reconhecíveis, não PDF. A cifra original não é sobrescrita por uma edição. Não há publicação automática de versões pessoais. Uma futura interface deverá apresentar Original / Minhas versões / Versões compartilhadas (esta última requer autorização e segurança próprias). O painel HTML legado não tem editor visual; rotas novas são para integração com a futura aplicação.

## Testes
```sh
python -m unittest -v
```
11 testes: carga do catálogo, deduplicação, pesquisa sem acento, consulta de fontes, importação, rejeição sem autorização, exigência de acorde, preservação da origem, histórico de duas edições, vínculo de referência, consulta externa simulada e exportação.

## Importação em lote (V0.5.1)
O servidor local aceita até 100 referências/cifras próprias ou licenciadas por requisição. O modo padrão é prévia; o banco não é alterado. Todos os itens são validados antes de gravar qualquer um. A mesma entrada reaproveita seu ID.

- POST /api/import-batch: {"items":[ ...objetos no formato de /api/imports... ],"commit":false}
- POST /api/import-chordpro: {"chordpro":"{title: Teste}\\n{artist: Autor}\\n[C]Texto fictício [G]fim","permission_confirmed":true,"permission_evidence":"Autoria própria","content_license":"Autoral","commit":false}
A importação ChordPro lê cada diretiva {title: ...} ou {t: ...}; aceita {artist: ...} ou {a: ...}. Se faltar artista, informe artist no objeto de requisição. Confirme a autorização aplicável a todos os itens, revise a prévia, e reenvie o mesmo objeto com commit:true. Para arquivos com permissões diferentes, use import-batch por item. Limite HTTP 2,1 MB. Nenhum arquivo ou letra é baixado da fonte pelo servidor.
Essas rotas são locais, não expostas pelo GitHub Raw. Nunca coloque as cifras pessoais em repositório público. O SongSelect foi cadastrado como fonte licenciada para consulta e exportação permitida pelo contrato aplicável; não foi integrada sua API.

## Correção de compatibilidade: index.json 1.1
A aplicação que esperava `records` diretamente em `api/index.json` agora recebe todos os 5.722 registros. Para listagem, não filtre por `full_chord`; mostre referências com `source_url` e, se disponível, `embed_url`. O arquivo `api/manifest.json` serve a clientes que preferem baixar por artista. O endpoint `api/teste_renderizacao.json` contém uma cifra original fictícia de teste, não faz parte do catálogo. A aplicação real precisa validar seu esquema e importar cifras completas apenas com autorização.

## Cifras integrais 0.6.0
Use `api/cifras_completas.json` (objeto com `records`) para a coleção pronta, ou o índice geral. `full_chord` é uma string ChordPro; `availability=offline_full` indica download integral. Exiba `attribution.text`, `attribution.link`, `license_url` e `source_url`; não imponha restrições incompatíveis com a licença. Adaptações de CC BY-SA exigem licença compatível. Não há cifras completas brasileiras nesta entrega.
