#!/usr/bin/env bash
# Varredura de segredos na arvore de trabalho e em TODO o historico git. Sai com 1 se achar algo.
# Padroes: chave OpenAI (sk-...), token de bot Telegram, URL postgres com senha, JWT, e NOME=valor literal longo.
PAT='(sk-[A-Za-z0-9_-]{20,}|[0-9]{8,10}:AA[A-Za-z0-9_-]{30,}|postgres(ql)?://[^ :"/]+:[^ @"]{3,}@|eyJ[A-Za-z0-9_-]{30,}\.[A-Za-z0-9_-]{20,}|(OPENAI_API_KEY|PASSWORD|SECRET|TOKEN)[[:space:]]*=[[:space:]]*[A-Za-z0-9_-]{12,}[[:space:]]*$)'
fail=0
echo "== arvore de trabalho (arquivos versionados + novos nao ignorados; .env local e ignorado de proposito) =="
if git grep -En --untracked -e "$PAT" -- . ":!scripts/scan_secrets.sh" | sed -E "s/(postgres(ql)?:\/\/[^:]*:)[^@]*@/***@/"; [ "${PIPESTATUS[0]}" = 0 ]; then fail=1; else echo "nenhum achado"; fi
echo "== historico git (todos os commits, linhas adicionadas) =="
if git log -p --all | grep -E '^\+' | grep -v "esperado postgresql://usuario:senha@host" | grep -E "$PAT"; then fail=1; else echo "nenhum achado"; fi
echo "== arquivos sensiveis versionados (.env, raw, logs) =="
if git ls-files | grep -E '(^|/)\.env$|data/raw/[^.]|\.log$'; then fail=1; else echo "nenhum"; fi
exit $fail
