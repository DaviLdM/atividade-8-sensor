#!/bin/sh
set -eu
cd "$(git rev-parse --show-toplevel)"
test -x .venv/bin/python && test -x .venv/bin/ruff || { echo "Falta .venv com Python e Ruff"; exit 1; }
if git config --get core.hooksPath >/dev/null; then echo "core.hooksPath já configurado. Confira antes de prosseguir."; exit 1; fi
for h in pre-commit prepare-commit-msg; do
  test ! -e "$(git rev-parse --git-path hooks)/$h" || { echo "Hook existente: $h"; exit 1; }
done
git diff --quiet HEAD -- || { echo "Há mudanças pendentes"; exit 1; }
ref=$(git rev-parse HEAD)
orig=$(git rev-parse --verify 'aa245ba^{commit}')
test "$(git rev-parse HEAD^)" = "$orig" || { echo "Esperado um commit de preparação após aa245ba"; exit 1; }
git diff --quiet "$orig" HEAD -- main.py musica.py tests data || { echo "Projeto alterado"; exit 1; }
dir="$(git rev-parse --absolute-git-dir)/sensor-hooks"
mkdir -p "$dir"
git show HEAD:sensor/verificar.py > "$dir/verificar.py"
for h in pre-commit prepare-commit-msg; do
  git show "HEAD:.githooks/$h" > "$dir/$h"
  chmod +x "$dir/$h"
done
git config --local sensor.base "$ref"
git config --local core.hooksPath "$dir"
echo "Sensor ativado em $ref"
