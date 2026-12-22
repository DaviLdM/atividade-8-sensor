# coding: utf-8
import json
import os
import shutil
import tempfile
import unittest
from urllib.parse import quote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
TMPDIR = tempfile.mkdtemp(prefix='ciframe-tests-')
os.environ['CIFRAME_DB_PATH'] = os.path.join(TMPDIR, 'sequencias.sqlite3')

import main

CHAVES_SEQUENCIA = {
    'id_unico_musica', 'id_artista', 'id_musica', 'nome_artista',
    'nome_musica', 'popularidade', 'acordes', 'genero', 'url'
}


def corresponde(cifra, seq):
    if not seq or len(seq) > len(cifra):
        return False
    return (set(cifra).issubset(set(seq)) and
            any(cifra[i:i + len(seq)] == seq
                for i in range(len(cifra) - len(seq) + 1)))


def esperados_para(seq, generos=None):
    obtidos = set()
    for musica in main.musicas.values():
        if generos is not None and musica.genero not in generos:
            continue
        if corresponde(musica.cifra, seq):
            obtidos.add(musica.id_unico_musica)
    return obtidos


class SequenciasTest(unittest.TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TMPDIR, ignore_errors=True)

    def setUp(self):
        self.client = main.app.test_client()

    def buscar_por_api(self, valor, generos=None):
        obtidos = set()
        chaves = set()
        pagina = 1
        while True:
            url = '/similares?sequencia=%s&pagina=%s' % (quote(valor, safe=','), pagina)
            if generos is not None:
                url += '&generos=' + quote(','.join(generos), safe=',')
            resposta = self.client.get(url)
            self.assertEqual(resposta.status_code, 200, url)
            dados = json.loads(resposta.data)
            if not dados:
                break
            if not chaves:
                chaves = set(dados[0].keys())
            obtidos.update(item['id_unico_musica'] for item in dados)
            pagina += 1
        return obtidos, chaves

    def test_matcher(self):
        self.assertTrue(main.sequencia_compativel(
            ['Am', 'F', 'C', 'Am'], ['Am', 'F', 'C']))
        self.assertFalse(main.sequencia_compativel(
            ['Am', 'F', 'C', 'Am'], ['F', 'Am', 'C']))
        self.assertFalse(main.sequencia_compativel(
            ['C', 'G', 'Am'], ['C', 'Am', 'G']))
        self.assertTrue(main.sequencia_compativel(['C', 'G', 'C'], ['C', 'G']))
        self.assertFalse(main.sequencia_compativel(['C', 'G'], ['C', 'G', 'C']))
        self.assertFalse(main.sequencia_compativel(['C', 'G', 'Am'], ['C', 'G']))
        self.assertFalse(main.sequencia_compativel(['Bm7', 'G'], ['BM7', 'G']))
        self.assertFalse(main.sequencia_compativel(['C', 'G'], []))

    def test_seed_idempotente(self):
        resposta = self.client.get('/sequencias')
        dados = json.loads(resposta.data)
        self.assertEqual([item['id'] for item in dados[:6]], [0, 1, 2, 3, 4, 5])
        self.assertEqual(dados[0]['nome'], 'Sequência de Bm')
        self.assertEqual(dados[0]['acordes'], ['Bm', 'G', 'D', 'A'])
        self.assertEqual(dados[5]['acordes'], ['C', 'C7', 'F', 'Fm'])

        main.inicializar_banco()
        dados_depois = json.loads(self.client.get('/sequencias').data)
        self.assertEqual(
            [item['id'] for item in dados_depois if item['id'] < 6],
            [0, 1, 2, 3, 4, 5])

    def test_api_contrato(self):
        resposta = self.client.get('/sequencias')
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.headers['Content-Type'], 'text/html; charset=utf-8')
        self.assertEqual(resposta.headers['Access-Control-Allow-Origin'], '*')

        self.assertEqual(json.loads(self.client.get('/similares?sequencia=NAOEXISTE').data), [])
        self.assertEqual(self.client.get('/similares?acordes=C,G&pagina=1').status_code, 200)

    def test_cadastro_validacao_e_duplicidade(self):
        resposta = self.client.post('/sequencias',
            data=json.dumps({'nome': 'Teste', 'acordes': ['C', 'G']}),
            content_type='application/json')
        self.assertEqual(resposta.status_code, 201)
        criado = json.loads(resposta.data)
        id_criado = criado['id']
        self.assertEqual(criado['nome'], 'Teste')
        self.assertEqual(criado['acordes'], ['C', 'G'])

        duplicata = self.client.post('/sequencias',
            data=json.dumps({'nome': 'Outro nome', 'acordes': ['C', 'G']}),
            content_type='application/json')
        self.assertEqual(duplicata.status_code, 409)
        corpo_duplicata = json.loads(duplicata.data)
        self.assertEqual(corpo_duplicata['erro'], 'sequência já cadastrada')
        self.assertEqual(corpo_duplicata['id'], id_criado)

        sem_nome = self.client.post('/sequencias',
            data=json.dumps({'acordes': ['G', 'Am']}),
            content_type='application/json')
        self.assertEqual(sem_nome.status_code, 201)
        self.assertIsNone(json.loads(sem_nome.data)['nome'])

        nome_vazio = self.client.post('/sequencias',
            data=json.dumps({'nome': '', 'acordes': ['C', 'F']}),
            content_type='application/json')
        self.assertEqual(nome_vazio.status_code, 201)
        self.assertIsNone(json.loads(nome_vazio.data)['nome'])

        com_repeticao = self.client.post('/sequencias',
            data=json.dumps({'acordes': ['C', 'G', 'C']}),
            content_type='application/json')
        self.assertEqual(com_repeticao.status_code, 201)
        ordem_diferente = self.client.post('/sequencias',
            data=json.dumps({'acordes': ['G', 'C']}),
            content_type='application/json')
        self.assertEqual(ordem_diferente.status_code, 201)

        invalidos = [
            {'acordes': ['C']},
            {'acordes': ['C'] * 13},
            {'acordes': ['C', 'XX']},
            {'acordes': 'C,G'},
            {'acordes': ['C', 7]},
            {'acordes': ['bm', 'g']},
            {'nome': 'a' * 81, 'acordes': ['C', 'G']},
            {'nome': 123, 'acordes': ['C', 'G']}
        ]
        for corpo in invalidos:
            resposta = self.client.post('/sequencias',
                data=json.dumps(corpo), content_type='application/json')
            self.assertEqual(resposta.status_code, 400, corpo)
            self.assertIn('erro', json.loads(resposta.data), corpo)

        resposta = self.client.post('/sequencias',
            data='nao-e-json', content_type='application/json')
        self.assertEqual(resposta.status_code, 400)
        self.assertIn('erro', json.loads(resposta.data))

    def test_busca_nova_sequencia_e_listagem(self):
        sequencia = ['Am', 'F']
        resposta = self.client.post('/sequencias',
            data=json.dumps({'nome': 'Nova', 'acordes': sequencia}),
            content_type='application/json')
        self.assertEqual(resposta.status_code, 201)
        criada = json.loads(resposta.data)

        catalogo = json.loads(self.client.get('/sequencias').data)
        ids = [item['id'] for item in catalogo]
        self.assertEqual(ids, sorted(ids))
        self.assertIn(criada, catalogo)

        esperados = esperados_para(sequencia)
        self.assertTrue(esperados)
        obtidos, chaves = self.buscar_por_api(','.join(sequencia))
        self.assertEqual(obtidos, esperados)
        self.assertEqual(chaves, CHAVES_SEQUENCIA)

    def test_busca_sequencia_com_repeticao(self):
        sequencia = ['G', 'Am', 'G']
        resposta = self.client.post('/sequencias',
            data=json.dumps({'acordes': sequencia}),
            content_type='application/json')
        self.assertEqual(resposta.status_code, 201)

        esperados = esperados_para(sequencia)
        self.assertTrue(esperados)
        obtidos, chaves = self.buscar_por_api(','.join(sequencia))
        self.assertEqual(obtidos, esperados)
        self.assertEqual(chaves, CHAVES_SEQUENCIA)

    def test_filtro_genero_na_busca_por_sequencia(self):
        sequencia = ['C', 'G', 'Am', 'F']
        por_genero = {}
        for musica in main.musicas.values():
            if corresponde(musica.cifra, sequencia):
                por_genero.setdefault(musica.genero, set()).add(musica.id_unico_musica)
        self.assertTrue(por_genero)

        generos = sorted(por_genero, key=lambda genero: (-len(por_genero[genero]), genero))[:2]
        combinacoes = [[generos[0]]]
        if len(generos) > 1:
            combinacoes.append(generos)

        for escolhidos in combinacoes:
            esperados = set().union(*(por_genero[genero] for genero in escolhidos))
            obtidos, chaves = self.buscar_por_api(','.join(sequencia), escolhidos)
            self.assertEqual(obtidos, esperados)
            self.assertEqual(chaves, CHAVES_SEQUENCIA)

        resposta = self.client.get('/similares?sequencia=C,G,Am,F&generos=NAOEXISTE')
        self.assertEqual(json.loads(resposta.data), [])

    def test_regressao_seis_sequencias(self):
        catalogo = json.loads(self.client.get('/sequencias').data)
        sequencias = {item['id']: item['acordes'] for item in catalogo if item['id'] < 6}

        esperados = {}
        with open('data/top/dataset_final.csv') as arquivo:
            arquivo.readline()
            for linha in arquivo:
                campos = linha.replace('"', '').replace('NA', '').rstrip('\n').split(',')
                if len(campos) < 9:
                    continue
                identificador = '%s_%s' % (campos[0], campos[1])
                for tag in campos[7].split(';'):
                    if tag.isdigit() and int(tag) < 6:
                        esperados.setdefault(int(tag), set()).add(identificador)

        self.assertEqual(sum(len(ids) for ids in esperados.values()), 514)
        self.assertEqual(
            {tag: len(ids) for tag, ids in esperados.items()},
            {0: 199, 1: 296, 2: 4, 3: 5, 4: 7, 5: 3})

        for id_seq, acordes in sequencias.items():
            valor = ','.join(acordes)
            obtidos, chaves = self.buscar_por_api(valor)
            self.assertEqual(obtidos, esperados[id_seq], 'sequência %s' % id_seq)
            self.assertEqual(chaves, CHAVES_SEQUENCIA)

            legados = set()
            pagina = 1
            while True:
                resposta = self.client.get(
                    '/similares?sequencia=%s&pagina=%s' % (valor.replace(',', ''), pagina))
                dados = json.loads(resposta.data)
                if not dados:
                    break
                legados.update(item['id_unico_musica'] for item in dados)
                pagina += 1
            self.assertEqual(legados, esperados[id_seq], 'sequência legada %s' % id_seq)


if __name__ == '__main__':
    unittest.main()
