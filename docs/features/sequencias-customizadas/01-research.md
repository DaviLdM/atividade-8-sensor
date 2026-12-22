# Pesquisa — Sequências de Acordes Customizadas

## Perguntas que você precisa responder

1. **Algoritmo de matching**: o que define "a sequência X aparece na música Y", dado que sequências cadastradas não terão a tag `SEQ_FAMOSA`? A ordem e as repetições importam? Que normalização é necessária?
2. **Validação da hipótese**: o algoritmo candidato reproduz exatamente os resultados das 6 sequências hardcoded, que hoje vêm da tag pré-computada?
3. **Banco de dados**: quais opções embarcadas cabem no `Dockerfile` único e local-only, e o que cada uma implica para persistência entre reinícios?
4. **Frontend existente**: o que `#/porsequencia` já faz e por que a lista hardcoded de 4 sequências difere das 6 do backend?

## Registro das descobertas

### Método dos experimentos

Os experimentos foram executados somente leitura, sem alterar a aplicação. O parser do CSV foi replicado a partir de `main.py:49-63`: `readlines()[1:]` (a primeira linha é descartada por `main.py:50`), `replace('"', '').replace('NA', '')[:-1]`, separação por `,` e `limpa_cifra` de `main.py:11-23`. A chave de identificação de música é `id_unico_musica = id_artista_id_musica` (`musica.py:20`), a mesma usada em `main.py:74`. Foram processadas 67.585 linhas; 8.141 não têm cifra; 514 têm alguma tag válida.

### 1. Estado atual e origem das tags

- `main.py:40-45` fixa 6 sequências (`BmGDA`, `CGAmF`, `EmG`, `CA7DmG7`, `GmF`, `CC7FFm`) como chaves de um dicionário com IDs `0..5`. `data/mapeamento_sequencias_famosas.txt:1-6` registra os mesmos pares ID/nome/cifra.
- `GET /similares?sequencia=...` (`main.py:170-201`) remove vírgulas da entrada (`main.py:191`) e responde somente se a string resultante for exatamente uma dessas chaves (`main.py:194-197`).
- `get_similares_por_sequencia` (`main.py:203-223`) não calcula similaridade: testa `str(id_seq) in musica.seqs_famosas` (`main.py:209`). A tag vem da coluna 7 do CSV (`main.py:33,63,71`).
- As tags foram pré-computadas durante a mineração em `scripts/generate_data_set.py:7-24,84-89`, a partir dos `<b>` da cifra do Cifraclub (`scripts/generate_data_set.py:69-75`). A regra efetiva do gerador era: a sequência aparece como **bloco contíguo e ordenado** na cifra **e todo acorde distinto da música pertence ao conjunto de acordes da sequência**, com as cifras convertidas para minúsculas antes da comparação.
- O CSV não contém tags múltiplas (`0-1` etc.): os 514 IDs tagueados têm exatamente um ID. O gerador, porém, concatena matches com `''.join(...)` (`scripts/generate_data_set.py:88`) enquanto o backend separa por `;` (`main.py:63`) — fragilidade latente, não observada nos dados.
- `main.py:50` descarta a primeira linha do CSV, que é uma música válida (`14 Bis — A Qualquer Tempo`) sem tag; isso não afeta a regressão.
- Para matching em tempo real é indispensável usar `musica.cifra` (`musica.py:16`), e não `musica.acordes` (`musica.py:17`): este último é uma lista derivada de `set`, sem ordem e sem repetições.

### 2. Definição candidata de matching e validação

Regra candidata, aplicada à cifra original de cada música:

> `R(cifra, seq) = existe i tal que cifra[i:i+len(seq)] == seq` **e** `set(cifra) ⊆ set(seq)`.

Comparação das alternativas contra os 514 IDs tagueados (todas com normalização de caixa aplicada de forma consistente nos dois lados):

| Regra | Total de correspondências (6 buscas) | Falsos positivos | Acertos sobre os 514 tags |
|---|---:|---:|---:|
| Bloco contíguo, sem exigir conjunto fechado | 6.459 | 5.945 | 514/514 |
| Subsequência ordenada não contígua | 28.641 | 28.127 | 514/514 |
| Apenas `set(seq) ⊆ set(cifra)` | 31.616 | 31.102 | 514/514 |
| **Contíguo + conjunto fechado (regra do gerador)** | **514** | **0** | **514/514** |

Por sequência, a regra escolhida reproduziu: `BmGDA` 199/199, `CGAmF` 296/296, `EmG` 4/4, `CA7DmG7` 5/5, `GmF` 7/7, `CC7FFm` 3/3 — comparando listas ordenadas de `id_unico_musica` na ordem em que as músicas aparecem no CSV.

Essa validação cobriu identificadores **e a ordem no CSV**, não a ordem bruta da resposta HTTP. `GET /similares` passa por `apply_filtro` (`main.py:265-272`), que concatena blocos por gênero na ordem de `generos = list(set(...))` (`main.py:92`): ao variar `PYTHONHASHSEED`, a ordem entre gêneros mudou, mas o conjunto de IDs de cada sequência permaneceu idêntico. O frontend reaplica `orderBy:'-popularidade'` (`static/templates/sequencia.html:42`). Logo, a ordem da API já não era estável entre processos; o critério de regressão é o conjunto de músicas.

**Esclarecimento sobre caixa**: o resultado 0/514 relatado antes ocorreu porque as sequências do teste estavam em minúsculas enquanto as cifras do CSV usam grafia como `Bm`, `G`, `Am`, `F#m`. Repetindo o experimento com grafia original nos dois lados, a comparação case-sensitive também dá 514/514:

| Grafia da sequência | Grafia da cifra | Acertos |
|---|---|---:|
| Original (`Bm,G,D,A` etc.) | Original (`Bm`, `G`, `D`, `A`...) | 514/514 |
| `lower()` | `lower()` | 514/514 |
| Original | `lower()` | 0/514 |
| `lower()` | Original | 0/514 |

Conclusão: a caixa não é requisito da regra em si; precisa apenas ser **consistente** entre sequência e cifra. A base contém simultaneamente `A#`/`Bb`, `D#`/`Eb`, `G#`/`Ab`, além de sufixos (`m7`, `7M`, `/`), então qualquer normalização adicional de enharmonia ou alias alteraria a semântica original.

### 3. Efeito de acordes repetidos

Repetições não são ruído descartável: elas fazem parte da definição de "sequência". Duas medições com a regra candidata:

| Sequência original | Cifra original | Cifra com dedup preservando ordem | Perdas com dedup | Músicas com >1 ocorrência do bloco |
|---|---:|---:|---:|---:|
| `Bm,G,D,A` | 199 | 92 | 109 | 186 |
| `C,G,Am,F` | 296 | 114 | 189 | 265 |
| `Em,G` | 4 | 3 | 1 | 4 |
| `C,A7,Dm,G7` | 5 | 3 | 2 | 4 |
| `Gm,F` | 7 | 7 | 0 | 6 |
| `C,C7,F,Fm` | 3 | 3 | 0 | 3 |

Exemplos de sequências customizadas com repetição:

| Sequência | Cifra original | Cifra com dedup |
|---|---:|---:|
| `C,G` | 20 | 10 |
| `C,G,C` | 17 | 0 |
| `C` | 17 | 17 |
| `C,C` | 2 | 0 |
| `Em,G` | 4 | 3 |
| `Em,G,Em` | 4 | 0 |
| `Bm,G,D,A` | 199 | 92 |
| `Bm,G,D,A,Bm` | 183 | 0 |

`C,G,C` encontra 17 das 20 músicas de `C,G` e é um subconjunto estrito dela; as duas não são a mesma sequência. Consequência direta para o cadastro com HTTP 409: a identidade de uma sequência precisa preservar **ordem e multiplicidade**. Usar `set(acordes)` como chave de duplicidade conflaria `C,G` com `C,G,C`.

### 4. Banco de dados

- `docs/adr/0001-local-only-docker-deploy.md` fixa container único, sem serviço externo. `Dockerfile:1-12` instala apenas `Flask` e `gunicorn` (`requirements.txt:4-5`) e roda gunicorn em `:8080`.
- `sqlite3` faz parte da stdlib do Python 3.9: não adiciona dependência nem serviço; um arquivo em `/app/db` atende ao pedido de diretório exclusivo, sem tocar em `data/top/*.csv`.
- O comando documentado em `README.md:16-19` não monta volume. Arquivo no writable layer sobrevive a `docker restart`, mas se perde com `docker run` novo a partir da imagem; um volume nomeado cobre os dois casos.
- Gunicorn roda com 1 worker por padrão. Com vários workers, o SQLite já serializa escritas via locking; WAL não é obrigatório, mas é recomendável por permitir leituras simultâneas a uma escrita (`https://www.sqlite.org/wal.html`).

### 5. Frontend existente

- `static/assets/js/controllers/sequencia.js:2-37` contém 4 sequências fixas: `Bm-G-D-A`, `C-G-Am-F`, `Gm-F` e `C-C7-F-Fm`. Faltam `Em-G` e `C-A7-Dm-G7`, que existem no backend.
- `sequencia.js:55-77` gera `similares?sequencia=Bm,G,D,A` com `createChordsString`; `main.py:191` remove as vírgulas e usa a string concatenada como chave.
- `static/templates/sequencia.html:6-8` renderiza o catálogo clicável via `df-hex`; `sequencia.html:19-38` mostra a sequência escolhida e o filtro de gênero; `sequencia.html:42-58` mostra os resultados.
- `static/assets/js/app.js:3-5` define uma constante `RESTAPI` com porta antiga, mas ela não é usada: as requisições são relativas à mesma origem.
- `GENEROS` também está hardcoded no JS (`app.js:6-58`), mas gêneros continuam no CSV; está fora do escopo da feature.
- A restrição anterior de não tocar no frontend foi explicitamente removida em `docs/adr/0003-lift-frontend-freeze.md`.

## Trade-offs identificados

### Algoritmo de matching

| Alternativa | Pró | Contra | Evidência |
|---|---|---|---|
| Tag `SEQ_FAMOSA` do CSV | Exatamente o comportamento atual; zero custo de cálculo | Não cobre sequências novas; depende de reprocessar o CSV | `main.py:203-223`; 514 tags |
| Bloco contíguo apenas | Intuitivo ("a sequência aparece tocada") | 5.945 falsos positivos frente ao comportamento atual | 6.459 encontradas vs. 514 esperadas |
| Subsequência ordenada não contígua | Tolera acordes interpostos entre os da sequência | 28.127 falsos positivos; muda demasiadamente o resultado | 28.641 encontradas |
| Apenas conjunto de acordes | Ignora ordem por completo | 31.102 falsos positivos | 31.616 encontradas |
| **Contíguo + conjunto fechado** | Reproduz 514/514 sem falsos positivos; uma única regra serve para antigas e novas | É restritiva: poucas músicas entram; exige comparar a cifra completa | 514 encontradas, 0 extras |

Normalização de caixa com `lower()`/`casefold()` nos dois lados é neutra para a regressão e tolera entrada do usuário em qualquer caixa; manter `A#` e `Bb` distintos preserva a semântica atual. Dedup da cifra ou da sequência destrói informação usada pelo matching.

### Banco de dados

| Alternativa | Dockerfile / dependências | Persistência | Concorrência / integridade |
|---|---|---|---|
| **SQLite em `/app/db` + volume nomeado** | Nenhuma mudança de imagem; stdlib | Sobrevive a `docker restart` e a novo `docker run` com volume | Transações e `UNIQUE`; 1 worker é suficiente hoje; WAL recomendável se aumentar workers |
| SQLite sem volume | Idem | Sobrevive só ao `restart` do mesmo container | Idem |
| Arquivo JSON/CSV solto | Nenhuma dependência | Igual ao SQLite | Sem transação/atômica; concorrência e duplicatas mais frágeis |
| TinyDB (JSON embarcado) | Nova dependência pure-Python; nenhum serviço | Arquivo único no mesmo volume | Simples para catálogo pequeno, mas sem transações/`UNIQUE` equivalentes; concorrência mais frágil |
| Postgres/MySQL | Serviço adicional, imagem/configuração novos | Robusta | Robusta, mas viola o ADR 0001 |

DuckDB também é embarcado, mas é orientado a analytics e não traria vantagem para um catálogo pequeno.

Só o catálogo de sequências vai para o banco; `musicas`/`generos` continuam no CSV carregado em memória (`AGENTS.md`, enunciado).

### Frontend

| Alternativa | Pró | Contra |
|---|---|---|
| Manter as 4 sequências hardcoded | Nenhuma mudança | Não reflete o catálogo real; impede cadastro; já diverge das 6 do backend |
| Carregar catálogo do backend e manter AngularJS/jQuery | Um catálogo só; cadastro anônimo; sem build; coerente com `docs/adr/0003-lift-frontend-freeze.md` | Exige novo endpoint de leitura/escrita e ajustes no template/controller legados |
| Buscar por ID em vez da string concatenada | Evita ambiguidade de nomes/chaves | Quebra a forma atual da URL usada por `sequencia.js:73`; precisaria de compatibilidade |
| Modernizar o framework | Melhor DX | Fora do escopo; ADR 0003 não autoriza reforma do stack, apenas mudanças pontuais |

### Evidência experimental consolidada

| Experimento | Resultado | Interpretação |
|---|---|---|
| 4 regras de matching × 514 tags | Apenas "contíguo + conjunto fechado" dá 0 extras | Única regra que passa no critério de regressão |
| 4 combinações de caixa | `orig/orig` e `lower/lower` = 514/514; mistas = 0/514 | 0/514 anterior foi artefato de comparação mista, não da regra |
| Dedup da cifra nas 6 originais | Perdas de até 189 músicas (`C,G,Am,F`) | Repetições na cifra são significativas |
| `C,G` vs `C,G,C` | 20 vs 17, interseção 17 | Chave de duplicidade deve preservar repetição |
| Contagem de tags no CSV | 514 IDs, nenhum com tag múltipla | Base é coerente com o parser atual de `;` |
| Ordenação dos resultados | Ordem do CSV preservada na validação; ordem da API varia com `PYTHONHASHSEED` | Regressão é por conjunto de músicas; a UI reordena por popularidade |

## Direcionamentos registrados para a próxima fase

Estes são encaminhamentos da discussão, não a proposta formal:

- Uma **única regra de matching** para todas as sequências: bloco contíguo e ordenado na cifra, com todos os acordes distintos da música contidos no conjunto da sequência, aplicada em tempo real sobre `musica.cifra`. As tags do CSV servem apenas como referência de regressão.
- Sequência duplicada retorna **HTTP 409**. A comparação de duplicidade considera a lista ordenada de acordes **com repetições preservadas**; nome opcional não entra nessa chave.
- O nome da sequência é **opcional**.
- Acordes enarmônicos (`A#`/`Bb`, `D#`/`Eb`, `G#`/`Ab`) permanecem **distintos**; sem transposição ou alias.
- Persistência com **SQLite em `/app/db`**, com **volume nomeado**; nenhum arquivo em `data/top` é alterado e o container continua único/local.
- Ponto que permanece em aberto para a Proposta: adotar `lower()`/`casefold()` nos dois lados ou exigir grafia canônica. Ambas as opções reproduzem 514/514; a escolha afeta apenas a tolerância à entrada do usuário.
- Nenhuma alteração foi feita no código da aplicação; apenas este documento foi consolidado.
