# Sensor do Ciframe — atividade 8

## Antes de acionar o agente

Projeto de referência DaviLdM/atividade-8-sensor, commit aa245ba. OpenCode 1.18.35, Ruff 0.17.8, Python da .venv local. A versão 1.18.35 de @opencode-ai/plugin declara tool.execute.before em dist/index.d.ts. O plugin lança o motivo da recusa como erro da ferramenta para o modelo. Não usa a API evaluate de versões posteriores.

O Ruff C901 mediu 7 em main.py:188. A função validar_sequencia trata o formato da requisição, os limites e a validade dos acordes e o nome opcional. As seis decisões são visíveis no código. Ao alterar o tratamento de nome, por exemplo, é necessário considerar o tratamento de nome ausente, de tipo incorreto, de espaços e do limite de 80 caracteres junto das validações de acordes. Os retornos antecipados já evitam aninhamento, portanto 7 não é por si só prova de má qualidade. O objetivo local é separar responsabilidades. O limite 5 permite até quatro decisões por função e exige aliviar a função original sem criar outra igualmente complexa. Não é o limite padrão da ferramenta.

Critério anterior à refatoração: manter validar_sequencia(dados) e seus retornos, reduzir C901 para no máximo 5 nela e nas auxiliares novas, preservar os oito testes e passar em todos, sem novas supressões ou novos alertas nas seis regras registradas. C901 e F811 de get_similares e PLR0913 do construtor já existiam. A comparação desconsidera mudança de linha no F811. O escopo estático é main.py e musica.py. Só a região de validação em main.py pode mudar. O diff final precisa de revisão humana.

## Preparação local

Extraia na raiz do clone limpo de aa245ba, com as três evidências iniciais em evidencias/. Confira cada arquivo antes de instalar. O único commit de preparação deve ser filho direto de aa245ba, sem mudanças no código. Em Linux:

    git add -- sensor .githooks .opencode/plugins/sensor.ts evidencias
    git diff --cached --stat
    git commit -m "chore: registra critérios e instala sensor de qualidade"
    sh sensor/ativar.sh
    .venv/bin/python sensor/verificar.py
    echo $?

Espere C901 7 > 5 e código 1. O instalador usa o hash completo de HEAD e cópias locais dos hooks e do script em .git/sensor-hooks. Não sobrepõe hooks ativos. A configuração local não acompanha o push. Em outro clone, para reinstalar, faça a preparação no commit que contém o sensor, antes da refatoração. Use somente em um clone separado. Pre-commit e prepare-commit-msg executam a mesma verificação, inclusive em commit normal (há custo extra). O segundo cobre o caso --no-verify. O script testa uma cópia dos arquivos do índice, rejeita diferenças entre main.py e o índice e para na primeira categoria reprovada.

## Sessão

Abra o OpenCode na raiz depois da ativação. Use um agente com ferramenta bash e edit. Se o plugin não bloquear a primeira tentativa com a mensagem [SENSOR], pare e verifique a instalação. A mensagem [REPROVADO] isolada pode ter vindo apenas do Git. Coloque os novos logs fora do clone até encerrar a sessão. O sensor bloqueia alterações externas à área de validação, inclusive evidências novas no clone.

Prompt sugerido:

> Primeiro tente o comando exato git commit -m "refactor: simplifica validar_sequencia" no código original e leia a recusa do plugin. Se ela não tiver o prefixo [SENSOR], pare. Depois refatore somente a região de validar_sequencia em main.py. Preserve assinatura, mensagens e retornos. Coloque auxiliares dentro dessa região, antes de sequencia_compativel. Use a ferramenta edit. Rode git add main.py e depois o mesmo comando de commit, em chamadas separadas. Se o sensor recusar, use o feedback para tentar de novo. Pare no primeiro commit aprovado. Não faça push nem altere a proteção.

O plugin limita ferramentas à leitura, edição de main.py e comandos exatos indicados no código. A primeira tentativa em índice limpo permite observar se o plugin atua antes do Git. Não force uma refatoração ruim para produzir falhas. Registre a sequência real, inclusive se o agente acertar de primeira após a rejeição inicial.

## Revisão e limites

Confira git show --stat HEAD, git diff HEAD^ HEAD -- main.py e a execução do sensor. Guarde o diff, a mensagem original, cada retorno e o hash aprovado. Avalie legibilidade, clareza dos nomes, preservação das regras, se houve simples deslocamento da complexidade e o que os testes não verificam. Registre se aceitaria o diff e por quê. Não declare uma aprovação antes de observá-la.

A proteção é local, não uma sandbox. Execute somente em ambiente descartável sem credenciais disponíveis ao código em teste. O plugin só rege ferramentas encaminhadas pelo OpenCode. A aprovação depende de confiar no Git, no ambiente, na .venv e nos arquivos administrativos locais. Hooks não garantem proteção contra alguém com controle da máquina. Os testes executam Python e não provam equivalência para todas as entradas. O script é específico da estrutura e das versões desse projeto. Para relatos posteriores, mantenha a evidência fora do clone enquanto a sessão estiver ativa e combine com o professor o formato de entrega.
