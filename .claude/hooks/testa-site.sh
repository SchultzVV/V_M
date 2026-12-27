#!/usr/bin/env bash
# Hook PostToolUse(Write|Edit): depois de editar um .py em services/site, roda
# os testes unitários dentro do container `site` (o host não tem as deps).
# Silencioso quando passa; em falha devolve o resumo ao Claude (exit 2).
set -u
f=$(jq -r '.tool_input.file_path // .tool_response.filePath // empty')
case "$f" in
  *services/site/legacy/*|*/__pycache__/*) exit 0 ;;
  *services/site/*.py) ;;
  *) exit 0 ;;
esac
docker ps --format '{{.Names}}' 2>/dev/null | grep -qx site || exit 0
if out=$(docker exec site python -m pytest tests/unit -q -x -p no:cacheprovider --no-header 2>&1); then
  exit 0
fi
{ echo "make test-unit falhou depois de editar $f:"; printf '%s\n' "$out" | tail -20; } >&2
exit 2
