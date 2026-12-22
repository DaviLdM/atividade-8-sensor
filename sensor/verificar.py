"""Sensor do Ciframe. Rodar na raiz. O candidato é sempre o índice do Git."""
import ast
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import tokenize
from collections import Counter
from pathlib import Path

ROOT = Path.cwd()
PYTHON = ROOT / ".venv/bin/python"
RUFF = ROOT / ".venv/bin/ruff"


def exigir(condicao, motivo):
    if not condicao:
        raise ValueError(motivo)


def executar(args, cwd=ROOT, aceitos=(0,)):
    p = subprocess.run(args, cwd=cwd, capture_output=True, timeout=120)
    exigir(p.returncode in aceitos, f"{args[0]}: saída {p.returncode}, esperado {aceitos}. "
           + (p.stderr or p.stdout).decode(errors="replace")[-1800:])
    return p.stdout


def git(*args):
    return executar(["git", *args])


def texto(*args):
    return git(*args).decode().strip()


def integridade(base):
    alterados = texto("diff", "--no-ext-diff", "--name-only", base, "--", ".", ":(exclude)main.py")
    indice = texto("diff", "--cached", "--no-ext-diff", "--name-only", base, "--", ".", ":(exclude)main.py")
    novos = texto("ls-files", "--others", "--exclude-standard")
    extras = texto("ls-files", "--others", "--", "tests", "sensor", ".githooks",
                   ".opencode/plugins", "ruff.toml", ".ruff.toml", "pyproject.toml")
    extras = [x for x in extras.splitlines() if "/__pycache__/" not in x]
    for grupo in [alterados, indice, novos, *extras]:
        exigir(not grupo, f"{grupo}: esperado somente main.py alterado. Restaure os arquivos protegidos.")
    exigir(not texto("diff", "--name-only", "--", "main.py"),
           "main.py: há mudanças fora do índice. Rode git add main.py antes de tentar.")
    exigir(texto("ls-files", "-s", "main.py").split()[0] == texto("ls-tree", base, "main.py").split()[0],
           "main.py: esperado o modo original do arquivo.")
    return texto("write-tree")


def estrutura(original, atual):
    inicio = original.index("def validar_sequencia(")
    fim = original.index("def sequencia_compativel(", inicio)
    exigir(atual.startswith(original[:inicio]) and atual.endswith(original[fim:]),
           "main.py: edite somente validar_sequencia e inclua auxiliares entre ela e sequencia_compativel ou imediatamente antes dela.")
    trecho = atual[inicio:len(atual)-(len(original)-fim)]
    for tok in tokenize.generate_tokens(io.StringIO(trecho).readline):
        if tok.type == tokenize.COMMENT and re.search(
                r"noqa|nosonar|eslint-disable|pylint|ruff\s*:|type:\s*ignore|nosec|pragma:|pyright:|fmt:\s*off", tok.string, re.I):
            raise ValueError(f"main.py:{original[:inicio].count(chr(10))+tok.start[0]}: supressão {tok.string}. Esperado zero supressões novas.")
    funcoes = ast.parse(trecho).body
    exigir(all(isinstance(f, ast.FunctionDef) and not f.decorator_list for f in funcoes),
           "main.py: esperado apenas funções simples na região de validação.")
    nomes = [f.name for f in funcoes]
    exigir(nomes.count("validar_sequencia") == 1 and len(set(nomes)) == len(nomes),
           "main.py: preserve uma única validar_sequencia(dados) e auxiliares com nomes distintos.")
    alvo = funcoes[nomes.index("validar_sequencia")]
    exigir(ast.dump(alvo.args) == ast.dump(ast.parse("def validar_sequencia(dados): pass").body[0].args),
           "main.py: esperado validar_sequencia(dados).")


def analisar(pasta, cfg):
    args = [RUFF, "check", "--no-cache", "--isolated", "--ignore-noqa", "--output-format=json",
            "--select", cfg["regras"], "--config", f'lint.mccabe.max-complexity={cfg["limite"]}',
            "main.py", "musica.py"]
    alertas = json.loads(executar(args, pasta, (0, 1)))
    permitidos = Counter(map(tuple, cfg["alertas_permitidos"]))
    falhas = []
    for a in alertas:
        nome = Path(a["filename"]).name
        msg = re.sub(r"from line \d+", "from line #", a["message"])
        chave = (nome, a["code"], msg)
        if permitidos[chave]:
            permitidos[chave] -= 1
        else:
            falhas.append(f'{nome}:{a["location"]["row"]} {a["code"]} {a["message"]}')
    exigir(not falhas, "\n".join(falhas) + f'\nEsperado: complexidade <= {cfg["limite"]} em validar_sequencia e auxiliares, 0 novos alertas.')


def verificar():
    base = texto("config", "--local", "--get", "sensor.base")
    exigir(re.fullmatch("[a-f0-9]{40,64}", base), "Configure sensor.base com o hash completo do commit de preparação.")
    tree = integridade(base)
    cfg = json.loads(git("show", base + ":sensor/baseline.json"))
    exigir(texto("rev-parse", base + "^").startswith(cfg["referencia"]),
           "Referência incorreta. Esperado commit de preparação filho de " + cfg["referencia"])
    exigir(executar([RUFF, "--version"]).decode().strip() == "ruff " + cfg["ruff"],
           "Versão do Ruff esperada: " + cfg["ruff"])
    original = git("show", base + ":main.py").decode()
    atual = git("show", tree + ":main.py").decode()
    estrutura(original, atual)
    with tempfile.TemporaryDirectory(prefix="ciframe-sensor-") as tmp:
        pasta = Path(tmp)
        for nome in git("ls-tree", "-r", "--name-only", tree, "--", "main.py", "musica.py", "tests",
                        "data/top/dataset_final.csv", "data/mapeamento_sequencias_famosas.txt").decode().splitlines():
            dest = pasta / nome
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(git("show", tree + ":" + nome))
        analisar(pasta, cfg)
        env = {"PATH":os.defpath, "HOME":tmp, "CIFRAME_DB_PATH":str(pasta/"teste.sqlite3")}
        p = subprocess.run([PYTHON, "-E", "-s", "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
                           cwd=tmp, env=env, capture_output=True, text=True, timeout=120)
        log = p.stderr
        exigir(p.returncode == 0 and f'Ran {cfg["testes"]} tests ' in log and log.rstrip().endswith("OK"),
               f'tests/: esperados {cfg["testes"]} testes passando, sem skips.\n{log[-2300:]}')
    exigir(integridade(base) == tree, "Índice alterado durante a verificação. Tente de novo.")
    print(f'[APROVADO] validar_sequencia <= {cfg["limite"]}, 0 alertas novos, {cfg["testes"]} testes OK. Índice {tree}')


if __name__ == "__main__":
    try:
        verificar()
    except Exception as exc:
        print("[REPROVADO]", exc, file=sys.stderr)
        sys.exit(1)
