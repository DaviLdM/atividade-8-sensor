# deciframe

Descubra as músicas que você já sabe tocar (e ainda não faz ideia). Busque por
título/artista, gênero, pelos acordes que você já manja, ou por sequências de
acordes famosas — o deciframe cruza isso com uma base de cifras e sugere
músicas parecidas.

Stack: backend Flask (Python) servindo uma API JSON + um frontend AngularJS
estático, numa base de dados carregada de um CSV em memória (sem banco).

## Rodando localmente

### Com Docker

```
docker build -t ciframe .
docker volume create ciframe-db
docker run -p 8080:8080 -v ciframe-db:/app/db ciframe
```

Acesse [http://localhost:8080](http://localhost:8080).

### Com virtualenv

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export CIFRAME_DB_PATH=./db/sequencias.sqlite3
python main.py
```

Acesse [http://localhost:5000](http://localhost:5000). O catálogo de sequências fica no caminho definido por `CIFRAME_DB_PATH`; em Docker o padrão é `/app/db/sequencias.sqlite3`.

---

Para convenções de contribuição, veja [CONTRIB.md](CONTRIB.md). Licença: [LICENSE](LICENSE).
