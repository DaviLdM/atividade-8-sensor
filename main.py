# coding: utf-8
import json
import os
import sqlite3
from flask import Flask, request
import sys
from musica import *
from collections import OrderedDict
import unicodedata

app = Flask(__name__)

def limpa_cifra(raw_cifra):
    cifra = []
    for m in raw_cifra:
        if m.strip() != '':
            # filtra tablaturas
            if '|' in m:
                acorde = m.split('|')[0].split()[0]
                cifra.append(acorde)
            # lida com acordes separados por espaço
            else:
                tokens = [token for token in m.split()]
                cifra += tokens
    return cifra

# colunas do csv
ARTISTA_ID = 0
MUSICA_ID = 1
ARTISTA = 2
MUSICA = 3
GENERO = 4
POPULARIDADE = 5
TOM = 6
SEQ_FAMOSA = 7
CIFRA = 8
TAM_PAGINA = 100
DB_PATH = os.environ.get('CIFRAME_DB_PATH', '/app/db/sequencias.sqlite3')

genero_musicas = {}
generos = set()
acordes = set()

musicas_dict = {}

f = open('data/top/dataset_final.csv')
f.readline()

for line in f:
    line = line.replace('"', '').replace('NA', '')[:-1]

    musica = line.split(',')
    musica[POPULARIDADE] = int(musica[POPULARIDADE].replace('.', ''))

    if musica[CIFRA] != '':
        musica[CIFRA] = limpa_cifra(musica[CIFRA].split(';'))
    else:
        musica[CIFRA] = []

    musica[SEQ_FAMOSA] = musica[SEQ_FAMOSA].split(";")

    # conjunto único de gêneros
    generos.add(musica[GENERO])

    # inclui música no dict de músicas
    musica_obj = Musica(musica[ARTISTA_ID], musica[ARTISTA],
            musica[MUSICA_ID], musica[MUSICA], musica[GENERO],
            int(musica[POPULARIDADE]), musica[SEQ_FAMOSA],
            musica[TOM], musica[CIFRA])

    musicas_dict[musica_obj.id_unico_musica] = musica_obj

    # conjunto único de acordes
    for acorde in musica_obj.acordes:
        acordes.add(acorde)

    # constrói dict mapeando gênero para músicas
    # deve ser usado para melhorar o desempenho das buscas
    if musica_obj.genero in genero_musicas:
        genero_musicas[musica_obj.genero].append(musica_obj)
    else:
        genero_musicas[musica_obj.genero] = [musica_obj]

# dicionário de músicas cujos valores são ordenados por popularidade
musicas = OrderedDict(sorted(musicas_dict.items(),
    key=lambda x: x[1].popularidade, reverse = True))

# para trabalhar melhor com json
generos = list(generos)

# ordena genero_musicas por popularidade
for k,v in genero_musicas.items():
    genero_musicas[k].sort(key = lambda x : x.popularidade, reverse = True)

f.close()

cifra_sets = {identificador: set(musica.cifra) for identificador, musica in musicas.items()}


def conectar_banco():
    conexao = sqlite3.connect(DB_PATH, timeout=5)
    conexao.row_factory = sqlite3.Row
    return conexao


def inicializar_banco():
    diretorio = os.path.dirname(DB_PATH)
    if diretorio:
        os.makedirs(diretorio, exist_ok=True)
    conexao = conectar_banco()
    try:
        with conexao:
            conexao.execute('''CREATE TABLE IF NOT EXISTS sequencias (
                id INTEGER PRIMARY KEY,
                nome TEXT,
                acordes TEXT NOT NULL,
                chave TEXT NOT NULL UNIQUE,
                chave_legada TEXT UNIQUE
            )''')
            with open('data/mapeamento_sequencias_famosas.txt') as arquivo:
                for linha in arquivo:
                    partes = linha.rstrip('\n').split(',', 2)
                    if len(partes) < 3:
                        continue
                    id_seq, nome, acordes_iniciais = partes
                    lista_acordes = [item.strip() for item in acordes_iniciais.split('-')]
                    chave = ','.join(lista_acordes)
                    conexao.execute(
                        'INSERT OR IGNORE INTO sequencias (id, nome, acordes, chave, chave_legada) VALUES (?, ?, ?, ?, ?)',
                        (int(id_seq), nome, json.dumps(lista_acordes), chave, chave.replace(',', '')))
    finally:
        conexao.close()


def sequencia_publica(linha):
    return {
        'id': linha['id'],
        'nome': linha['nome'],
        'acordes': json.loads(linha['acordes'])
    }


def listar_sequencias():
    conexao = conectar_banco()
    try:
        linhas = conexao.execute(
            'SELECT id, nome, acordes FROM sequencias ORDER BY id').fetchall()
        return [sequencia_publica(linha) for linha in linhas]
    finally:
        conexao.close()


def buscar_sequencia(valor):
    conexao = conectar_banco()
    try:
        linha = conexao.execute(
            'SELECT id, nome, acordes FROM sequencias '
            'WHERE chave = ? OR chave_legada = ? '
            'ORDER BY CASE WHEN chave = ? THEN 0 ELSE 1 END LIMIT 1',
            (valor, valor, valor)).fetchone()
        return sequencia_publica(linha) if linha else None
    finally:
        conexao.close()


def criar_sequencia(nome, lista_acordes):
    chave = ','.join(lista_acordes)
    conexao = conectar_banco()
    try:
        try:
            with conexao:
                cursor = conexao.execute(
                    'INSERT INTO sequencias (nome, acordes, chave) VALUES (?, ?, ?)',
                    (nome, json.dumps(lista_acordes), chave))
        except sqlite3.IntegrityError:
            linha = conexao.execute(
                'SELECT id, nome, acordes FROM sequencias WHERE chave = ?',
                (chave,)).fetchone()
            return None, sequencia_publica(linha)
        linha = conexao.execute(
            'SELECT id, nome, acordes FROM sequencias WHERE id = ?',
            (cursor.lastrowid,)).fetchone()
        return sequencia_publica(linha), None
    finally:
        conexao.close()


def _acordes_sequencia_validos(lista_acordes):
    for item in lista_acordes:
        if not isinstance(item, str):
            return False
        if item not in acordes:
            return False
    return True


def _erro_lista_acordes(lista_acordes):
    if not isinstance(lista_acordes, list):
        return 'A sequência deve ter entre 2 e 12 acordes.'
    if not 2 <= len(lista_acordes) <= 12:
        return 'A sequência deve ter entre 2 e 12 acordes.'
    if not _acordes_sequencia_validos(lista_acordes):
        return 'Acorde inválido.'
    return None


def _normalizar_nome_sequencia(nome):
    if nome is None:
        nome = ''
    if not isinstance(nome, str):
        return None, 'O nome deve ser texto.'
    nome = nome.strip()
    if len(nome) > 80:
        return None, 'O nome deve ter no máximo 80 caracteres.'
    return nome or None, None


def validar_sequencia(dados):
    if not isinstance(dados, dict):
        return None, 'Corpo JSON inválido.'
    erro = _erro_lista_acordes(dados.get('acordes'))
    if erro:
        return None, erro
    nome, erro = _normalizar_nome_sequencia(dados.get('nome'))
    if erro:
        return None, erro
    return (nome, dados.get('acordes')), None


def sequencia_compativel(cifra, seq, cifra_conjunto=None):
    if not seq or len(seq) > len(cifra):
        return False
    conjunto = cifra_conjunto if cifra_conjunto is not None else set(cifra)
    if not conjunto.issubset(set(seq)):
        return False
    return any(cifra[i:i + len(seq)] == seq for i in range(len(cifra) - len(seq) + 1))


inicializar_banco()


@app.route('/')
def index():
    return app.send_static_file('index.html')
''' Busca por músicas que possuem no título ou no nome do artista o argumento passado por key.
params: key e generos (opcional). Caso generos não sejam definidos, a busca não irá filtrar por gênero.
exemplo 1: /search?key=no dia em que eu saí de casa
exemplo 2: /search?key=no dia em que eu saí de casa&generos=Rock,Samba '''

@app.route('/<path:path>')
def static_proxy(path):
  # send_static_file will guess the correct MIME type
  return app.send_static_file(path)

@app.route('/search')
def busca():
    generos_tag = request.args.get('generos', [])
    pagina_tag = request.args.get('pagina','1')
    keys = request.args.get('key').lower()
    keys = remover_combinantes(keys).split(' ')

    generos_key = generos
    if generos_tag:
        generos_key = generos_tag.split(',')

    collection = apply_filtro(musicas.values(), generos_key)
    out = []

    for musica in collection:
        text = '%s %s' % (musica.nome_artista.lower(), musica.nome_musica.lower())
        text_list = remover_combinantes(text).split(' ')
        if all(key in text_list for key in keys):
            matches = {
                'id_unico_musica' : musica.id_unico_musica,
                'id_artista' : musica.id_artista,
                'id_musica' : musica.id_musica,
                'nome_artista' : musica.nome_artista,
                'nome_musica' : musica.nome_musica,
                'genero' : musica.genero,
                'url' : musica.url,
            }
            out.append(matches)
    return json.dumps(get_pagina(out, pagina_tag))

# cópia
def remover_combinantes(string):
    string = unicodedata.normalize('NFD', string)
    return u''.join(ch for ch in string if unicodedata.category(ch) != 'Mn')

''' Retorna as músicas armazenadas no sistema (ordenados por popularidade).
    O serviço é paginado. Cada página tem tamanho 100, por default.
    params: pagina. Caso não seja definida a página, o valor default é 1.
    exemplo 1: /musica?pagina=2
    exemplo 2: /musica'''
@app.route('/musicas')
def get_musicas():
    return json.dumps([v.__dict__ for v in musicas.values()])

@app.route('/generos')
def get_generos():
    return json.dumps(generos)

@app.route('/acordes')
def get_acordes():
    return json.dumps(list(acordes))

@app.route('/sequencias', methods=['GET'])
def get_sequencias():
    return json.dumps(listar_sequencias())

@app.route('/sequencias', methods=['POST'])
def post_sequencias():
    dados, erro = validar_sequencia(request.get_json(silent=True))
    if erro:
        return json.dumps({'erro': erro}), 400
    criada, existente = criar_sequencia(*dados)
    if existente:
        return json.dumps({'erro': 'sequência já cadastrada', 'id': existente['id']}), 409
    return json.dumps(criada), 201

@app.route('/musica/<m_id>/')
def get_musica(m_id):
    return json.dumps(musicas[m_id].__dict__)

@app.route('/similares')
def get_similares():
    # tratando request
    acordes_tag = request.args.get('acordes')
    id_musica_tag = request.args.get('id_unico_musica')
    sequencia_tag = request.args.get('sequencia')
    pagina_tag = request.args.get('pagina','1')

    # se não existir, filtra por todos.
    generos_tag = request.args.get('generos')
    generos_key = generos
    if generos_tag:
        generos_key = generos_tag.split(',')

    acordes = []
    if acordes_tag:
        acordes = acordes_tag.split(',')
    elif id_musica_tag:
        musica = musicas[id_musica_tag]
        acordes = musica.acordes
    elif sequencia_tag:
        registro = buscar_sequencia(sequencia_tag)
        similares = []

        if registro:
            similares = get_pagina(get_similares_por_sequencia(registro['acordes'], generos_key), pagina_tag)
        return json.dumps(similares)

    similares = get_similares(acordes, generos_key, id_musica_tag)

    return json.dumps(get_pagina(similares, pagina_tag))

def get_similares_por_sequencia(seq, generos_key):
    # filtra para melhor desempenho
    collection = apply_filtro(musicas.values(), generos_key)

    similares = []
    for musica in collection:
        if sequencia_compativel(musica.cifra, seq, cifra_sets[musica.id_unico_musica]):
            similar = {
                'id_unico_musica' : musica.id_unico_musica,
                'id_artista' : musica.id_artista,
                'id_musica' : musica.id_musica,
                'nome_artista' : musica.nome_artista,
                'nome_musica' : musica.nome_musica,
                'popularidade' : musica.popularidade,
                'acordes' : musica.acordes,
                'genero' : musica.genero,
                'url' : musica.url,
            }
            similares.append(similar)

    return similares


def get_pagina(colecao, pagina_tag):
    sl = (int(pagina_tag) - 1)*TAM_PAGINA
    return colecao[sl:sl+TAM_PAGINA]

def get_similares(acordes, generos_key, id_musica = None):

    # filtra para melhor desempenho
    collection = apply_filtro(musicas.values(), generos_key)

    similares = []
    for musica in collection:

        if musica.id_unico_musica != id_musica:

            inter = set(acordes).intersection(set(musica.acordes))
            diff = set(musica.acordes) - set(acordes)

            # somente as que tiverem interseção e as que forem
            # dos generos solicitados.
            if len(inter) > 0:
                similar = {
                        'id_unico_musica' : musica.id_unico_musica,
                        'id_artista' : musica.id_artista,
                        'id_musica' : musica.id_musica,
                        'nome_artista' : musica.nome_artista,
                        'nome_musica' : musica.nome_musica,
                        'popularidade' : musica.popularidade,
                        'acordes' : musica.acordes,
                        'genero' : musica.genero,
                        'url' : musica.url,
                        'diferenca' : list(diff),
                        'intersecao' : list(inter)
                }

                similares.append(similar)

    # ordenados por menor diferença, maior interseção e maior popularidade.
    return sorted(similares, key=lambda x: (len(x['diferenca']), -len(x['intersecao'])))

## Filtra a coleção de músicas por gênero.
def apply_filtro(musicas, generos_key):
    # filtra para melhor desempenho
    collection = []
    for genero in generos_key:
        if genero in generos:
            collection += genero_musicas[genero]
    return collection

@app.after_request
def add_header(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    return response

if __name__ == '__main__':
    app.run(debug=True)
