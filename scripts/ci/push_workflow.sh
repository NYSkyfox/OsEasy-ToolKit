#!/usr/bin/env bash
# 把新增的 CI 文件推到 github.com/NYskyfox/Os-Easy（只新增文件，不碰已有工作流）
#
# 用法（令牌从环境变量读，不写进文件、不回显）：
#   GITHUB_TOKEN=<TOKEN> bash scripts/ci/push_workflow.sh
#   GITHUB_TOKEN=<TOKEN> bash scripts/ci/push_workflow.sh --trigger   # 推完直接触发一次
#
# 需要令牌权限：Contents: Read and write；想顺带触发工作流再加 Actions: Read and write。
set -euo pipefail

REPO="${REPO:-NYskyfox/Os-Easy}"
BRANCH="${BRANCH:-}"
WORKDIR="${WORKDIR:-/tmp/oseasy-ci-push}"
TRIGGER=0
[[ "${1:-}" == "--trigger" ]] && TRIGGER=1

if [[ -z "${GITHUB_TOKEN:-}" ]]; then
  echo "缺少 GITHUB_TOKEN：把 GitHub 令牌放进环境变量后重跑" >&2
  echo "  GITHUB_TOKEN=*** bash $0" >&2
  exit 2
fi

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"

# 用 extraheader 传令牌：不出现在命令行参数、不会被 ps/netstat 看到，也不会写进 .git/config
AUTH_B64="$(printf 'x-access-token:%s' "$GITHUB_TOKEN" | base64 | tr -d '\n')"
GIT=(git -c "http.extraheader=AUTHORIZATION: basic $AUTH_B64")

echo "==> 克隆 $REPO（浅克隆）"
rm -rf "$WORKDIR"
"${GIT[@]}" clone --depth 1 "https://github.com/$REPO.git" "$WORKDIR"
cd "$WORKDIR"

if [[ -z "$BRANCH" ]]; then
  BRANCH="$(git rev-parse --abbrev-ref HEAD)"
fi
echo "==> 目标分支：$BRANCH"

echo "==> 复制新增文件（已有工作流一个都不动）"
mkdir -p .github/workflows scripts/ci
cp "$ROOT/.github/workflows/mmpc-e2e-probe.yml" .github/workflows/
cp "$ROOT/scripts/ci/mmpc_e2e.ps1" scripts/ci/
cp "$ROOT/scripts/ci/fake_target.py" scripts/ci/

# 新文件是 untracked，git diff 看不到它们，必须看 status 才不会误判"无需提交"
if [[ -z "$(git status --porcelain)" ]]; then
  echo "==> 文件内容没有变化，无需提交"
else
  git add .github/workflows/mmpc-e2e-probe.yml scripts/ci/mmpc_e2e.ps1 scripts/ci/fake_target.py
  git -c user.name='OsEasy CI' -c user.email='ci@local' commit -m \
    "ci: 新增 MMPC 端到端探测工作流（安装服务 → 9030 → Agent 回连）"
  echo "==> 推送"
  "${GIT[@]}" push origin "HEAD:$BRANCH"
fi

if [[ "$TRIGGER" == "1" ]]; then
  echo "==> 触发工作流（workflow_dispatch）"
  code="$(curl -sS -o /tmp/dispatch.json -w '%{http_code}' -X POST \
    -H "Authorization: Bearer $GITHUB_TOKEN" \
    -H 'Accept: application/vnd.github+json' \
    "https://api.github.com/repos/$REPO/actions/workflows/mmpc-e2e-probe.yml/dispatches" \
    -d "{\"ref\":\"$BRANCH\"}")"
  echo "HTTP $code"; cat /tmp/dispatch.json 2>/dev/null || true; echo
  [[ "$code" == "204" ]] || { echo "触发失败（204 才是成功）" >&2; exit 1; }
  echo "==> 已触发，去 Actions 页面看 'MMPC 端到端探测'"
fi

echo "==> 完成"