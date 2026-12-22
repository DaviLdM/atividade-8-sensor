# Relatório de testes — Sequências de Acordes Customizadas

## Cobertura

Suíte `tests/test_sequencias.py`, executada com `unittest` e Flask test client, sem dependências além de `requirements.txt`. Foram **8 testes**, todos aprovados em cerca de 2,7s.

- `test_matcher`: bloco contíguo ordenado, conjunto fechado de acordes, repetições na cifra e na sequência, ordem invertida e distinção exata `Bm7`/`BM7`.
- `test_seed_idempotente`: as 6 originais aparecem com IDs `0..5`, nomes e acordes de `data/mapeamento_sequencias_famosas.txt`; uma segunda inicialização não duplica registros.
- `test_api_contrato`: `GET /sequencias` responde `200` com `Content-Type: text/html; charset=utf-8` e CORS `*`; `GET /similares?sequencia=NAOEXISTE` retorna `[]`; o fluxo por `acordes` continua respondendo.
- `test_cadastro_validacao_e_duplicidade`: cadastro anônimo retorna `201` com o ID gerado; nome ausente e nome vazio viram `null`; `400` para 1 acorde, 13 acordes, acorde fora do vocabulário, `acordes` como string, elemento numérico, grafia lowercase (`bm`/`g`), nome com 81 caracteres, nome não texto e JSON inválido; todos os erros `400` trazem a chave `erro`; duplicata retorna `409` com `erro` e o **mesmo ID** do cadastro original; `C,G,C` e `G,C` são distintos de `C,G`.
- `test_busca_nova_sequencia_e_listagem`: cadastra `Am,F`, confirma que `GET /sequencias` está ordenado por `id` e contém a sequência criada, e compara `GET /similares?sequencia=Am,F` com um matcher de referência independente; também valida as chaves do payload.
- `test_busca_sequencia_com_repeticao`: cadastra `G,Am,G` e verifica que a busca encontra exatamente as músicas previstas pelo matcher de referência, incluindo o payload.
- `test_filtro_genero_na_busca_por_sequencia`: usa a original `C,G,Am,F` e compara os resultados com filtro de um gênero e de dois gêneros; `generos=NAOEXISTE` retorna `[]`; payload conferido nos dois casos.
- `test_regressao_seis_sequencias`: detalhada abaixo.

Os testes de busca usam um matcher de referência implementado no próprio arquivo de teste, em vez de chamar `main.sequencia_compativel`, para não validar a função contra ela mesma.

Verificação adicional: `node --check static/assets/js/controllers/sequencia.js` passou e o template servido pelo container contém o formulário de cadastro.

## Teste de regressão obrigatório

As 6 sequências originais precisam continuar retornando os mesmos resultados de antes da migração para o banco de dados.

Para cada uma das 6 sequências, o teste carrega os acordes de `GET /sequencias`, percorre `GET /similares?sequencia=<acordes>&pagina=N` até uma página vazia (`TAM_PAGINA = 100`) e compara o **conjunto** de `id_unico_musica` com o conjunto esperado lido da coluna de tags do CSV (`row[7]`). A ordem da resposta HTTP não é critério, pois `apply_filtro` agrupa gêneros a partir de um `set`. O payload também é conferido: `id_unico_musica`, `id_artista`, `id_musica`, `nome_artista`, `nome_musica`, `popularidade`, `acordes`, `genero` e `url`.

As formas legadas sem vírgulas (`BmGDA`, `CGAmF`, `EmG`, `CA7DmG7`, `GmF`, `CC7FFm`) agora são percorridas em todas as páginas e comparadas por **igualdade de conjuntos**, não apenas por subconjunto da primeira página.

Resultado: aprovado. Contagens por sequência: `0→199`, `1→296`, `2→4`, `3→5`, `4→7`, `5→3`; soma e união = 514 IDs. As tags do CSV foram usadas apenas como oráculo do teste; o runtime não as consulta.

Persistência em Docker também verificada: imagem `ciframe:verificacao`, volume `ciframe-db-verificacao`, container na porta 8080. O seed trouxe exatamente 6 sequências; após `POST` da sequência `["C","G"]` (ID `6`), um `docker restart` e depois `docker rm -f` + novo `docker run` com o mesmo volume mantiveram o ID `6`. Um volume novo, em container separado, começou com exatamente 6 sequências. Os artefatos de verificação foram removidos ao final.

## Como rodar

```
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export CIFRAME_DB_PATH=./db/sequencias.sqlite3
python -m unittest discover -s tests -v
```

Para repetir a checagem de persistência em Docker:

```
docker build -t ciframe .
docker volume create ciframe-db
docker run -d --name ciframe-check -p 8080:8080 -v ciframe-db:/app/db ciframe
curl -s http://localhost:8080/sequencias
curl -s -X POST -H 'Content-Type: application/json' -d '{"nome":"Check","acordes":["C","G"]}' http://localhost:8080/sequencias
docker restart ciframe-check
docker rm -f ciframe-check
docker run -d --name ciframe-check -p 8080:8080 -v ciframe-db:/app/db ciframe
curl -s http://localhost:8080/sequencias
```

## O que ficou de fora

- Testes funcionais no navegador: serão executados manualmente. O que foi automatizado aqui é apenas a sintaxe do controller (`node --check`) e a presença do formulário no HTML servido.
- Testes unitários do frontend AngularJS: o projeto não tem runner de JS; a checagem de sintaxe cobre apenas a sintaxe.
- Ordem dos resultados HTTP da busca: deliberadamente não testada, pois já era instável antes da mudança.
- Rate limiting, login, transposição, enarmonia e normalização de caixa: fora do escopo aprovado.
- WAL e múltiplos workers gunicorn: o deploy atual usa 1 worker; a ADR 0002 prevê reavaliar se isso mudar.
- Teste de carga com centenas de cadastros ou concorrência de escrita: o catálogo é pequeno e anônimo; a suíte completa com 67.585 músicas termina em cerca de 2,7s.
