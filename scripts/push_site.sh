#!/usr/bin/env bash
# 사이트 변경을 커밋해 main 에 올린다 — 리포트를 고치는 워크플로(archive·summarize-url·delete-report)가 함께 쓴다.
#   bash scripts/push_site.sh "커밋 메시지"
#   GITHUB_OUTPUT 에 committed=true|false 를 남긴다. 올리지 못했으면 종료 코드 1.
#
# 실행하는 동안 다른 쪽이 먼저 올리는 일은 늘 있다. 그때 충돌로 끝내면 그 실행이 만든 글을 다 잃으므로,
# 받아서 <글 단위로> 합친 뒤 다시 올린다(merge_site_json.py · .gitattributes 의 merge=site).
set -uo pipefail
msg=${1:?커밋 메시지가 필요합니다}
out=${GITHUB_OUTPUT:-/dev/null}
finish() { echo "committed=$1" >> "$out"; exit "$2"; }

git config user.name  "github-actions[bot]"
git config user.email "github-actions[bot]@users.noreply.github.com"
git config merge.site.name "site data 3-way merge"
git config merge.site.driver "python3 scripts/merge_site_json.py %O %A %B %P"

# 중간에 끊긴 실행이 남긴, 목록에 없는 글을 올리지 않는다
python3 scripts/merge_site_json.py --tidy
git add -A site/
if git diff --cached --quiet; then
  echo "변경 사항 없음"
  finish false 0
fi
git commit -q -m "$msg" || finish false 1

for i in 1 2 3 4 5; do
  if git push -q origin HEAD:main; then
    echo "push 완료 (시도 $i)"
    finish true 0
  fi
  echo "push 거부됨 — 그 사이 올라온 것을 받아 합치고 다시 시도합니다 ($i/5)"
  if git fetch -q origin main; then
    if ! git rebase origin/main; then
      git rebase --abort || true
      echo "::error::원격 변경과 충돌해 자동으로 합치지 못했습니다"
      finish false 1
    fi
    # 같은 영상의 글이 먼저 올라와 목록에서 빠진 내 글은 파일도 뺀다
    python3 scripts/merge_site_json.py --tidy origin/main
    git add -A site/
    git diff --cached --quiet || git commit -q --amend --no-edit --allow-empty
  fi
  sleep $((i * ${PUSH_WAIT_SEC:-3}))
done
echo "::error::5회 시도했지만 push 하지 못했습니다"
finish false 1
