#!/usr/bin/env bash
# commit_back.sh <path> <message>: commit one path and push it, also when another run pushed in between
set -u
git config user.name "denwix-guides-bot"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add "$1"
if git diff --cached --quiet; then echo "Nothing to commit"; exit 0; fi
git commit -q -m "$2 ($(date -u +%Y-%m-%dT%H:%MZ))"
for i in 1 2 3 4 5; do
  git pull -q --rebase --autostash -X ours origin "$GITHUB_REF_NAME" && git push -q origin "HEAD:$GITHUB_REF_NAME" && exit 0
  git rebase --abort 2>/dev/null || true
  sleep $((i * 5))
done
echo "Push failed" >&2; exit 1
