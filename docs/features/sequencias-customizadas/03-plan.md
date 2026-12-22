# Plano — Sequências de Acordes Customizadas

## Passos

1. [x] **Preparar a infraestrutura mínima**
   - Adicionar `db/` a `.gitignore` e `.dockerignore`.
   - Atualizar o comando `docker run` em `README.md` e `AGENTS.md` para incluir `-v ciframe-db:/app/db`.
   - Manter `requirements.txt` inalterado: `sqlite3` e `unittest` fazem parte da stdlib.
   - Definir `DB_PATH` em `main.py` como `os.environ.get('CIFRAME_DB_PATH', '/app/db/sequencias.sqlite3')` e criar o diretório com `os.makedirs(..., exist_ok=True)` para permitir desenvolvimento fora do Docker.

2. [x] **Implementar e testar o matcher isolado**
   - Em `main.py`, criar a função de compatibilidade: bloco contíguo e ordenado em `musica.cifra` (`musica.py:16`) **e** `set(cifra) ⊆ set(seq)`.
   - Não usar `musica.acordes` (`musica.py:17`), `lower()`, transposição ou tags `SEQ_FAMOSA`.
   - Criar `tests/test_sequencias.py` com `unittest`: bloco contíguo, ordem invertida, repetições, sequência maior que a cifra, e distinção `Bm7`/`BM7`.

3. [x] **Criar a camada SQLite**
   - Em `main.py`, executar `CREATE TABLE IF NOT EXISTS sequencias (...)` na inicialização.
   - Colunas: `id INTEGER PRIMARY KEY`, `nome TEXT`, `acordes TEXT NOT NULL`, `chave TEXT NOT NULL UNIQUE`, `chave_legada TEXT UNIQUE`.
   - Semear as 6 originais com IDs fixos `0..5` e nomes de `data/mapeamento_sequencias_famosas.txt:1-6`, usando `INSERT OR IGNORE`.
   - Preencher `chave_legada` com `BmGDA`, `CGAmF`, `EmG`, `CA7DmG7`, `GmF` e `CC7FFm`.
   - Implementar helpers para listar ordenado por `id`, buscar por `chave`/`chave_legada` e inserir com transação curta e `busy_timeout`.
   - Testar que um segundo startup não duplica o seed e que o próximo ID é `6`.

4. [x] **Expor a API do catálogo**
   - `GET /sequencias`: `json.dumps` de `[{id, nome, acordes}]`; `nome` nulo quando ausente.
   - `POST /sequencias`: body JSON `{"nome": "...", "acordes": [...]}`; `201` com o objeto criado, `400` para inválido e `409` com `{"erro": "...", "id": <id_existente>}`.
   - Validar `acordes` como array de 2 a 12 strings exatas presentes no vocabulário carregado do CSV (`main.py:39,77-78`); validar `nome` trimado de até 80 caracteres, virando `NULL` quando vazio.
   - Usar `request.get_json(silent=True)` para não transformar payload inválido em 500.
   - Testar via Flask test client: `201`, `400`, `409` com ID, ordem/repetição na chave e manutenção de `Content-Type: text/html` e CORS.

5. [x] **Refatorar `GET /similares` e rodar a regressão**
   - Substituir o dict hardcoded `sequencias` (`main.py:40-45`) pela consulta ao SQLite.
   - Manter a precedência `acordes` → `id_musica` → `sequencia` (`main.py:184-197`), o filtro de gêneros, a paginação (`main.py:35,226-228`) e o payload atual.
   - Aceitar `Bm,G,D,A` e o valor legado `BmGDA`; sequência desconhecida continua retornando `[]`.
   - Rodar cada uma das 6 sequências em todas as páginas,comparar conjuntos de `id_unico_musica` com os IDs esperados na coluna de tags do CSV (`row[7]`), ignorando ordem.
   - Oráculo esperado por tag: `0→199`, `1→296`, `2→4`, `3→5`, `4→7`, `5→3`; soma e união = 514. As tags são usadas apenas no teste, nunca em runtime.
   - Medir o tempo de resposta; se o scan ficar caro, pré-calcular `set(cifra)` em memória no load, sem alterar `musica.py`.

6. [x] **Atualizar o frontend AngularJS**
   - Em `static/assets/js/controllers/sequencia.js`, remover as quatro sequências hardcoded (`2-37`), carregar `GET /sequencias` na inicialização, manter `pesquisarPorSequencia`, `createChordsString`, URLs relativas e cor uniforme `#2E1C74`.
   - Em `static/templates/sequencia.html`, adicionar formulário com `nome` opcional, input de acordes com `list` alimentada por `GET /acordes` e botão "Cadastrar"; manter filtro de gêneros e resultados inalterados.
   - No controller, enviar `POST /sequencias`; no `201`, incluir a nova sequência no catálogo e buscá-la; no `409`, exibir a mensagem e selecionar o `id` retornado; no `400`, mostrar o erro no mesmo painel.
   - Preservar AngularJS 1.4.9, jQuery, `.success/.error` e ausência de build; `static/assets/js/app.js` não muda.

7. [x] **Verificar, documentar e encerrar**
   - Rodar `python -m unittest discover -s tests`.
   - Validar persistência em Docker: subir com volume novo → conferir 6 originais → cadastrar → `docker restart` → `docker rm -f` + `docker run` com o mesmo volume → conferir que o cadastro permanece.
   - Conferir manualmente `#/porsequencia`: catálogo dinâmico, sugestões de grafia, cadastro, `409` e busca da sequência nova.
   - Preencher `docs/features/sequencias-customizadas/04-test-report.md` com cobertura, resultado da regressão, persistência, comando exato e o que ficou de fora.
   - Não avançar para novas fases do RePPIT sem autorização.

## Arquivos afetados

| Arquivo | Mudança |
|---|---|
| `main.py` | Matcher, SQLite/seed/helpers, `GET/POST /sequencias`, refatoração de `/similares`, remoção do dict `sequencias`. |
| `musica.py` | Nenhuma; `cifra` (`musica.py:16`) continua sendo a fonte do matching. |
| `static/assets/js/controllers/sequencia.js` | Catálogo via API, remoção do hardcoded, submit do cadastro e tratamento `201/400/409`. |
| `static/templates/sequencia.html` | Formulário de cadastro, `datalist` de acordes e mensagens de erro. |
| `static/assets/js/app.js` | Nenhuma; `RESTAPI` segue sem uso. |
| `.gitignore` | Incluir `db/`. |
| `.dockerignore` | Incluir `db/`. |
| `requirements.txt` | Nenhuma; nenhuma dependência nova. |
| `README.md` | Documentar `docker run` com `-v ciframe-db:/app/db`. |
| `AGENTS.md` | Atualizar instrução local de execução/verificação com o volume nomeado. |
| `tests/test_sequencias.py` | Novo: testes unitários, API via Flask test client e regressão das 6 sequências. |
| `docs/features/sequencias-customizadas/03-plan.md` | Este plano. |
| `docs/features/sequencias-customizadas/04-test-report.md` | Preenchido na verificação final. |
| (novo) schema/migração do banco | Nenhum arquivo novo: `CREATE TABLE IF NOT EXISTS` e seed ficam em `main.py`, conforme a proposta e a ADR 0002. |

## Riscos e mitigação

| Risco | Como perceber | Mitigação |
|---|---|---|
| Regressão diferente dos 514 IDs | Teste por sequência falha | Usar somente `musica.cifra`, sem dedup, `lower()` ou tags; comparar conjuntos de `id_unico_musica` de todas as páginas. |
| Ordem instável da resposta HTTP | Teste ingênuo falha entre processos | Nunca comparar ordem; `apply_filtro` (`main.py:266-272`) agrupa gêneros a partir de `list(set(...))`. |
| Confusão `Bm7`/`BM7` ou lowercase inválido | Cadastro aceita grafia errada; da base têm 151 colisões de caixa | Validação exata contra o vocabulário do CSV + `datalist` no frontend; teste explícito. |
| `/app/db` ausente ou não gravável | `OperationalError` no startup | `os.makedirs(..., exist_ok=True)` e override por `CIFRAME_DB_PATH` no desenvolvimento local. |
| Seed duplicado ou ID inicial incorreto | `GET /sequencias` com mais de 6 itens; novo ID ≠ 6 | `INSERT OR IGNORE` com IDs fixos `0..5`; testar após restart. |
| Duplicata com ordem/repetição diferente | `409` indevido ou ausente | `chave = ','.join(acordes)` exata; testar `C,G`, `G,C` e `C,G,C`. |
| URL legada sem vírgula para de funcionar | `?sequencia=BmGDA` retorna `[]` | Preencher `chave_legada` para as 6 originais e testar as seis formas antigas. |
| Payload inválido no POST gera 500 | Teste de API recebe 500 | `request.get_json(silent=True)` e validação explícita antes do INSERT. |
| Scan de 67.585 músicas fica lento | Tempo de resposta alto na regressão | Medir no teste; se necessário, pré-calcular `set(cifra)` em memória no load sem mudar `musica.py`. |
| Volume esquecido na execução | Cadastro some ao recriar container | Prova obrigatória: `docker run` → POST → `docker restart` → `docker rm -f` + mesmo volume → GET. |
| Mudança acidental de API | Cliente legado quebra; testes de contrato falham | Manter `json.dumps(...)` como string, status por tupla, CORS, paginação e payload; não trocar por `jsonify`. |

## Definição de pronto

- `POST /sequencias` cadastra sequências anônimas com `201`; nome vazio vira `null`; `acordes` respeita 2–12 entradas exatas do vocabulário; inválidos retornam `400`; duplicatas retornam `409` com o `id` existente.
- `GET /sequencias` lista as 6 originais e as cadastradas, ordenadas por `id`.
- A busca por sequência cadastrada funciona em `GET /similares?sequencia=...`; as formas `Bm,G,D,A` e `BmGDA` continuam valendo para as originais; filtro de gêneros, paginação e payload permanecem iguais; sequência desconhecida retorna `[]`.
- **Regressão obrigatória das 6 originais**: para cada sequência, percorrer todas as páginas até esvaziar, reunir os `id_unico_musica` e comparar conjuntos com os IDs esperados da coluna de tags do CSV, ignorando ordem. Contagens: `0→199`, `1→296`, `2→4`, `3→5`, `4→7`, `5→3`; soma e união = 514.
- **Persistência no Docker**: com o volume `ciframe-db`, o cadastro sobrevive a `docker restart` e a `docker rm -f` seguido de novo `docker run`; um volume novo começa com exatamente as 6 originais, sem duplicatas.
- Em ambiente local sem Docker, `CIFRAME_DB_PATH` aponta para `./db/sequencias.sqlite3` e o fluxo de cadastro/busca funciona da mesma forma.
- Respostas continuam sendo `json.dumps(...)` com `Content-Type: text/html`, cabeçalho CORS e status HTTP corretos; nenhuma dependência de terceiros é adicionada.
- `python -m unittest discover -s tests` passa, a checagem manual em `#/porsequencia` passa e `04-test-report.md` registra cobertura, regressão, persistência e o que ficou de fora.
- Nenhuma etapa posterior do RePPIT é iniciada sem autorização.
