# Proposta — Sequências de Acordes Customizadas

## Abordagem escolhida

### Algoritmo de matching

Uma única regra vale para as 6 sequências originais e para qualquer sequência cadastrada: a lista de acordes da sequência deve aparecer como **bloco contíguo e ordenado** na cifra da música, e **todos os acordes distintos da música devem pertencer ao conjunto de acordes da sequência**. Em símbolos: `existe i tal que cifra[i:i+len(seq)] == seq` e `set(cifra) ⊆ set(seq)`.

A comparação é feita sobre `musica.cifra` (`musica.py:16`), não sobre `musica.acordes` (`musica.py:17`), que é derivado de `set` e perde ordem e repetições. Não há `lower()`, transposição ou equivalência entre enarmônicos: a grafia é exata. As tags `SEQ_FAMOSA` do CSV deixam de participar da decisão e permanecem apenas como referência de regressão.

Essa regra foi escolhida porque reproduziu os 514 IDs originalmente tagueados sem nenhum falso positivo, enquanto as alternativas produziram 5.945 (bloco contíguo sem conjunto fechado), 28.127 (subsequência não contígua) e 31.102 (apenas conjunto) resultados extras. Manter uma única regra evita duas semânticas convivendo e garante que sequências novas tenham exatamente o mesmo comportamento das antigas.

A regressão será verificada comparando os **conjuntos de `id_unico_musica` de todas as páginas**, independentemente da ordem. A paginação continua com `TAM_PAGINA = 100` (`main.py:35,226-228`); percorrem-se as páginas até esvaziar. A ordem bruta da resposta HTTP não é critério: `apply_filtro` (`main.py:266-272`) agrupa por gêneros vindos de `list(set(...))` (`main.py:92`), o que já variava entre processos antes da mudança, e o frontend reaplica `orderBy:'-popularidade'`.

### Banco de dados

O catálogo de sequências passa a morar em um arquivo SQLite único em `/app/db/sequencias.sqlite3`, montado com um volume nomeado `ciframe-db:/app/db`. O `Dockerfile:1-12` não muda: `sqlite3` faz parte da stdlib do Python 3.9, não há novo serviço e o ADR 0001 permanece válido. `db/` entra em `.gitignore` e `.dockerignore` para não versionar nem embutir dados locais na imagem. O comando de execução documentado passa a incluir o volume.

Não há ORM nem framework de migration: na inicialização, `CREATE TABLE IF NOT EXISTS` e um seed idempotente inserem as 6 sequências originais com os IDs `0..5` e os nomes de `data/mapeamento_sequencias_famosas.txt:1-6`. Sequências novas recebem os IDs seguintes. Uma conexão é aberta por requisição, com transação curta e `busy_timeout`; o gunicorn continua com 1 worker, então WAL não é habilitado agora — a decisão seria reavaliada apenas se o número de workers mudasse.

Somente o catálogo de sequências vai para o banco. Músicas, gêneros e cifras continuam sendo lidos de `data/top/dataset_final.csv` em memória, como hoje.

### Esquema de dados (alto nível)

Uma tabela `sequencias`:

- `id INTEGER PRIMARY KEY` — IDs `0..5` reservados para as originais; novos IDs automáticos a partir de 6.
- `nome TEXT` — opcional; `NULL` quando omitido ou vazio.
- `acordes TEXT NOT NULL` — array JSON ordenado, com grafia exata e repetições preservadas.
- `chave TEXT NOT NULL UNIQUE` — `','.join(acordes)`, usada para detectar duplicatas. Ordem e multiplicidade fazem parte da identidade: `C,G` e `C,G,C` são sequências diferentes.
- `chave_legada TEXT UNIQUE` — preenchida só para as 6 originais (`BmGDA`, `CGAmF`, `EmG`, `CA7DmG7`, `GmF`, `CC7FFm`), permitindo URLs antigas sem vírgulas.

O nome não entra na chave de duplicidade. Nenhuma coluna do CSV é alterada.

### API

- `GET /sequencias` — retorna `json.dumps` de um array ordenado por `id`, com `{id, nome, acordes}`. `nome` aparece como `null` quando ausente.
- `POST /sequencias` — recebe JSON `{"nome": "...", "acordes": ["C", "G", "Am"]}`, sem login. Retorna `201` com o objeto criado, `400` com `{"erro": "..."}` para entrada inválida e `409` com `{"erro": "sequência já cadastrada", "id": <id_existente>}` quando `chave` já existe. O ID existente no `409` permite que o frontend selecione a sequência correta em vez de tentar inserir de novo.
- `GET /similares?sequencia=...` — assinatura inalterada. Aceita `Bm,G,D,A` (formato já enviado por `sequencia.js:73`) e também o valor legado `BmGDA` via `chave_legada`. Filtro por `generos`, paginação por `pagina`, payload e comportamento "sequência desconhecida retorna `[]`" permanecem iguais. A precedência atual de `acordes` e `id_musica` sobre `sequencia` (`main.py:184-197`) é mantida.
- Todos os endpoints continuam retornando `json.dumps(...)` como string, sem `jsonify`; status HTTP é aplicado por tupla (`return json.dumps(x), 201`). O cabeçalho CORS de `main.py:274-277` continua vale para as novas rotas.

Validação do cadastro:

- `acordes` deve ser um array com **2 a 12** strings. O mínimo de 2 evita entradas que não são progressão e que retornam resultados muito amplos — o experimento com apenas `C` encontrou 17 músicas. O máximo de 12 acomoda sequências longas sem permitir colar uma cifra inteira e mantém a varredura em memória barata.
- Cada acorde deve existir exatamente no vocabulário já carregado do CSV (`main.py:39,77-78`, exposto por `/acordes`). A grafia exata preserva distinções reais da base, como `Bm7` e `BM7` (151 colisões de caixa foram medidas na pesquisa); o frontend oferece sugestões para o usuário escolher a grafia correta.
- `nome` é opcional, trimado e limitado a **80 caracteres** — suficiente para um rótulo curto e evita poluir a listagem; valores vazios viram `NULL`.
- Não há login, porque o catálogo é explicitamente aberto e anônimo.

### Frontend

`static/assets/js/controllers/sequencia.js:2-37` perde as quatro sequências hardcoded e passa a carregar `GET /sequencias` na inicialização, montando os objetos de exibição com a cor uniforme já usada hoje (`#2E1C74`). O clique continua chamando `pesquisarPorSequencia`, com `createChordsString` e a URL relativa atuais; o filtro de gênero e a renderização dos resultados (`static/templates/sequencia.html:19-58`) não mudam.

Em `static/templates/sequencia.html:1-16` entra um formulário pequeno: campo `nome` opcional e campo de acordes com `list` alimentada por `GET /acordes`, para sugerir apenas grafias válidas, mais um botão "Cadastrar". No controller, `POST /sequencias` envia o array separado por vírgulas já normalizado pelo input; no `201`, a sequência é acrescentada ao catálogo e passa a ser pesquisada imediatamente; no `409`, a mensagem informa que ela já existe e a sequência retornada pelo `id` é selecionada; no `400`, o erro de validação aparece no mesmo painel.

Mantém-se AngularJS 1.4.9, jQuery, `.success/.error`, URLs relativas e ausência de build. A constante `RESTAPI` de `app.js:3-5` continua sem uso.

## Alternativas consideradas e descartadas

- **Manter as tags para as 6 originais e calcular só para novas**: regressão trivial, mas duas regras de matching passariam a coexistir e poderiam divergir se o CSV fosse regenerado. Descartada em favor da regra única.
- **Bloco contíguo sem conjunto fechado, subsequência não contígua ou apenas conjunto de acordes**: todas recuperam os 514 tags, mas adicionam milhares de falsos positivos; não atendem ao critério de "mesmos resultados".
- **TinyDB/DuckDB ou JSON/CSV solto**: embarcados, mas TinyDB e DuckDB adicionam dependência sem ganho para um catálogo pequeno, e JSON/CSV não oferecem `UNIQUE`/transação para o `409`.
- **Postgres/MySQL**: exigiriam serviço adicional, contrariando o ADR 0001 e a restrição de container único.
- **SQLite sem volume nomeado**: sobreviveria a `docker restart`, mas perderia os cadastros ao recriar o container a partir da imagem.
- **Buscar apenas por ID**: eliminaria ambiguidade, mas quebraria as URLs e o catálogo existentes; por isso o ID aparece no `409`, não na busca.
- **Normalizar caixa ou enarmônicos**: `lower()` é neutro para a regressão, mas a base tem colisões como `Bm7`/`BM7`; escolheu-se grafia exata com sugestões no frontend para não alterar a semântica.
- **Modernizar o frontend ou extrair a paleta de acordes do controller de acordes**: a ADR 0003 permite tocar no legado, mas não pede reforma do stack; um campo com sugestões resolve o cadastro sem refatorar `#/poracordes`.

## Escopo explícito

**Dentro do escopo:**

- Tabela SQLite em `/app/db`, seed das 6 originais e volume nomeado.
- Matcher único em tempo real sobre `musica.cifra`.
- `GET /sequencias`, `POST /sequencias` e compatibilidade de `GET /similares`.
- Validação de acordes, nome opcional e `409` com ID existente.
- Catálogo dinâmico e formulário em AngularJS.
- Ajustes em `.gitignore`, `.dockerignore` e nas instruções de `docker run`.
- ADR 0002 e, nas fases seguintes, plano e relatório de testes com a regressão por conjuntos de IDs de todas as páginas.

**Fora do escopo (e por quê):**

- Migrar músicas/gêneros para o banco: o enunciado fixa que continuam no CSV em memória.
- Login, permissões ou rate limiting: o catálogo é aberto e anônimo por requisito.
- Transposição, aliases enarmônicos ou normalização de sufixos: mudariam os 514 resultados de referência.
- Trocar `json.dumps` por `jsonify`: mudança real de API, explicitamente vetada.
- Cloud, múltiplos serviços ou alteração do `Dockerfile`: contrariam a ADR 0001.
- Modificar o CSV ou o pipeline de mineração: as tags permanecem como dado histórico, apenas não são usadas na busca.
- Reforma do AngularJS/stack frontend: separado desta feature pela ADR 0003.
