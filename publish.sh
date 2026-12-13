#!/bin/bash
# 发布到 GitHub Pages: https://<owner>.github.io/<repo>/
# 用法: ./publish.sh [repo名]   默认 macsoft-index
set -euo pipefail
cd "$(dirname "$0")"

REPO="${1:-macsoft-index}"
OWNER="$(gh api user -q .login)"

# 1) 本地仓库
if [ ! -d .git ]; then
  git init -b main -q
fi
git add -A
git -c user.name="$OWNER" -c user.email="${OWNER}@users.noreply.github.com" \
    commit -q -m "chore: 更新资源索引 $(date +%Y-%m-%d)" 2>/dev/null || echo "· 无新变更"

# 2) 远程仓库（已存在则直接 push）
if gh repo view "$OWNER/$REPO" >/dev/null 2>&1; then
  echo "· 仓库已存在: $OWNER/$REPO"
  git remote get-url origin >/dev/null 2>&1 || git remote add origin "https://github.com/$OWNER/$REPO.git"
else
  gh repo create "$OWNER/$REPO" --public --source=. --remote=origin \
     --description "Mac 资源索引 · 本地/在线浏览（仅索引，不托管文件）" >/dev/null
  echo "· 已创建: $OWNER/$REPO"
fi

git push -u origin main

# 3) 打开 Pages
if gh api "repos/$OWNER/$REPO/pages" >/dev/null 2>&1; then
  echo "· Pages 已启用"
else
  gh api "repos/$OWNER/$REPO/pages" -X POST \
     -f "source[branch]=main" -f "source[path]=/" >/dev/null
  echo "· Pages 已启用"
fi

echo
echo "等待首次构建（约 30-60 秒）…"
for i in $(seq 1 20); do
  sleep 8
  CODE=$(curl -o /dev/null -sS -w '%{http_code}' --max-time 10 "https://$OWNER.github.io/$REPO/" || true)
  echo "  [$i] HTTP $CODE"
  [ "$CODE" = "200" ] && { echo; echo "✓ https://$OWNER.github.io/$REPO/"; exit 0; }
done
echo "构建仍在进行，稍后访问: https://$OWNER.github.io/$REPO/"
