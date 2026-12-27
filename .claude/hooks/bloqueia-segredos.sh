#!/usr/bin/env bash
# Hook PreToolUse(Bash) — RF8 do CLAUDE.md: nenhum segredo versionado.
# Recebe o JSON do Claude Code em stdin e NEGA `git add|commit|stage` que
# envolva .env, ml_tokens.json, instagram_session.json ou *.pem(.bak).
# Dois casos: o comando cita o arquivo, ou é um add/commit em massa
# (-A, ., -u, -a) e há um segredo modificado/não rastreado que entraria.
set -u
input=$(cat)
cmd=$(printf '%s' "$input" | jq -r '.tool_input.command // empty')
[ -z "$cmd" ] && exit 0
# ignora o que está entre aspas: mensagem de commit pode falar de ".env",
# e um script de teste pode citar "git add x" como string sem executar nada
cmd_sem_aspas=$(printf '%s' "$cmd" | sed -E "s/\"[^\"]*\"//g; s/'[^']*'//g")
case "$cmd_sem_aspas" in
  *"git add"*|*"git commit"*|*"git stage"*) ;;
  *) exit 0 ;;
esac

secret_re='(^|[^A-Za-z0-9_.-])\.env($|[^A-Za-z0-9_.-])|\.env\.(local|dev|prod|production|development)|ml_tokens\.json|instagram_session\.json|\.pem(\.bak)?($|[^A-Za-z0-9_])'
motivo=""
if printf '%s' "$cmd_sem_aspas" | grep -Eq "$secret_re"; then
  motivo="o comando cita um arquivo de segredo"
elif printf '%s' "$cmd_sem_aspas" | grep -Eq 'git add( +-[A-Za-z-]+)* +(-A|--all|\.|-u|--update)( |$)|git commit( +-[A-Za-z-]+)* +(-a|--all|-am|-aF)( |$)'; then
  dir=$(printf '%s' "$input" | jq -r '.cwd // empty')
  [ -z "$dir" ] && dir="${CLAUDE_PROJECT_DIR:-.}"
  suspeitos=$(git -C "$dir" status --porcelain=v1 --untracked-files=all 2>/dev/null \
    | cut -c4- | grep -E "$secret_re" | grep -v '\.example$' | head -5 | tr '\n' ' ')
  [ -n "$suspeitos" ] && motivo="um add/commit em massa levaria arquivo de segredo: $suspeitos"
fi
[ -z "$motivo" ] && exit 0

jq -n --arg r "Hook de segredos bloqueou: $motivo. Tire do índice (git rm --cached <arquivo>), confira o .gitignore e repita citando só os arquivos certos." \
  '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"deny",permissionDecisionReason:$r}}'
exit 0
