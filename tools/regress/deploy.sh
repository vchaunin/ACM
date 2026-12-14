#!/usr/bin/env bash
# Выкатка тестового сайта (staging/) на рабочий (корень репозитория) и откат.
#   tools/regress/deploy.sh                 # выкатить staging → корень, отметка deploy-ГГГГММДД-ЧЧММ
#   tools/regress/deploy.sh rollback TAG    # вернуть файлы сайта в корне к состоянию отметки TAG
#   tools/regress/deploy.sh list            # последние отметки
# Коммит и отправку делает тот, кто запускает (скрипт только готовит изменения и ставит отметку после коммита).
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
SITE_DIRS="roles manager visionary carer quizzes practicum assets cookies privacy"
SITE_FILES="index.html"

case "${1:-deploy}" in
  deploy)
    [ -z "$(git status --porcelain -- staging)" ] || { echo "В staging/ есть незакоммиченные правки — сначала закоммитьте их"; exit 1; }
    cp -a staging/. ./
    # удалить с прода файлы, которых больше нет в staging
    for d in $SITE_DIRS; do
      [ -d "$d" ] || continue
      git ls-files "$d" | while read -r f; do [ -e "staging/$f" ] || git rm -q "$f"; done
    done
    git add -A -- $SITE_DIRS $SITE_FILES
    diff -rq staging . -x staging -x .git -x tools 2>/dev/null | grep -v "^Only in \.:" && { echo "Прод не совпадает со staging"; exit 1; } || true
    git status --short -- $SITE_DIRS $SITE_FILES
    echo "Готово к коммиту. После коммита: git tag deploy-$(date -u +%Y%m%d-%H%M) && git push origin main --tags"
    ;;
  rollback)
    TAG="${2:?укажите отметку, см. deploy.sh list}"
    git checkout "$TAG" -- $SITE_DIRS $SITE_FILES
    for d in $SITE_DIRS; do
      git ls-files "$d" | while read -r f; do git cat-file -e "$TAG:$f" 2>/dev/null || git rm -q "$f"; done
    done
    git status --short -- $SITE_DIRS $SITE_FILES
    echo "Файлы прода возвращены к $TAG. Закоммитьте и отправьте."
    ;;
  list) git tag -l 'deploy-*' --sort=-creatordate | head -10 ;;
  *) echo "deploy | rollback TAG | list"; exit 1 ;;
esac
