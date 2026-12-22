// OpenCode 1.18.35: devolve o erro da ferramenta ao agente na mesma sessão.
import { execFileSync } from "node:child_process"
import { resolve } from "node:path"

export const Sensor = async ({ directory, worktree }) => {
  const root = resolve(worktree || directory)
  const reject = msg => { throw new Error("[SENSOR] " + msg) }
  return {
    "tool.execute.before": async ({ tool }, { args }) => {
      if (["read","glob","grep","todowrite","question"].includes(tool)) return
      if (["edit","write","multiedit"].includes(tool)) {
        if (resolve(root,args.filePath || "") !== resolve(root,"main.py"))
          reject("Edite somente main.py. Testes, configurações e sensor são protegidos.")
        return
      }
      if (tool === "apply_patch") {
        const lines = (args.patchText || "").split(/\r?\n/).filter(x=>x.trim().startsWith("***"))
        if (lines.join("\n") !== "*** Begin Patch\n*** Update File: main.py\n*** End Patch")
          reject("Patch permitido somente para atualizar main.py, sem mover arquivos.")
        return
      }
      if (tool !== "bash") reject("Ferramenta fora do escopo: " + tool)
      if (resolve(root,args.workdir || ".") !== root || resolve(directory) !== root)
        reject("Abra o OpenCode na raiz do projeto.")
      const cmd = args.command
      if (["git status --short","git diff -- main.py","git diff --cached -- main.py","git add main.py"].includes(cmd)) return
      if (cmd !== 'git commit -m "refactor: simplifica validar_sequencia"')
        reject('Comando não permitido. Use git add main.py e depois git commit -m "refactor: simplifica validar_sequencia" sem opções extras.')
      try {
        const opts = {cwd:root, encoding:"utf8",timeout:150000,stdio:"pipe"}
        const dir = execFileSync("git",["rev-parse","--git-path","sensor-hooks"],opts).trim()
        execFileSync(resolve(root,".venv/bin/python"),["-I",resolve(root,dir,"verificar.py")],opts)
      } catch(e) { reject(String(e.stderr || e.message)) }
    }
  }
}
