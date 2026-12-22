# CifrasDB
Banco de dados independente de cifras gospel, com integração via API, múltiplas fontes e versionamento de cifras.

## V0.5 — edição pública
**5.706 registros de catálogo, 0 cifras integrais publicadas.** Inclui Harpa Cristã (640 entradas numeradas), Cantor Cristão (581), artistas, ministérios e corinhos. Os registros são referências, não cifras verificadas nem necessariamente composições únicas.

- [Catálogo JSON](catalogo_inicial.json): metadados UTF-8, IDs estáveis e referências de origem.
- [Fontes registradas](fontes.json): catálogo de fontes, modos de busca e restrições.
- [Guia da integração](GUIA_INTEGRACAO.md): endpoints, importação e versões pessoais.

URL direta (somente leitura):
`https://raw.githubusercontent.com/artstampoficial-sertao/CifrasDB/main/catalogo_inicial.json`

## Serviço local
Python 3, sem dependências adicionais.
```sh
python cifrasdb.py init
python cifrasdb.py serve
```
Painel: http://127.0.0.1:8765
Exemplos: `GET /api/search?q=Fernandinho`, `GET /api/sources`, `GET /api/export`, `POST /api/imports`, `POST /api/versions`.
Teste: `python -m unittest -v`.

O servidor é apenas local; não há hospedagem da API remota, autenticação nem autorização multiusuário. Não exponha a API diretamente à Internet. Os dados pessoais, edições e cifras autorizadas importadas devem ficar em banco privado, não neste repositório. Não há extração do Cifra Club. Os conectores externos são experimentais; o catálogo de títulos pode conter atribuições não verificadas.
