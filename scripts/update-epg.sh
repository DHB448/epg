#!/usr/bin/env bash
# =============================================================================
# 拉取上游公开 XMLTV EPG，校验有效后写入工作区 epg/，并生成 index.json。
# 本脚本只更新工作区文件，不做任何 git 提交（提交由 GitHub Actions 工作流完成）。
# 某个上游失败时保留上一次的旧文件，不会把节目单清空；脚本正常跑完返回 0。
# =============================================================================
set -u

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EPG_DIR="${REPO_ROOT}/epg"
INDEX_FILE="${EPG_DIR}/index.json"
mkdir -p "${EPG_DIR}"

# 上游 EPG 源清单：“保存到仓库的文件名|上游地址”，均为公开 XMLTV。
# epg_cn 频道最全、约 7 天预告；epg_51zmt 频道少、文件小、更新稳。
SOURCES="
epg_cn.xml.gz|https://epg.pw/xmltv/epg_CN.xml.gz
epg_51zmt.xml.gz|http://epg.51zmt.top:8000/e.xml.gz
"

NOW="$(TZ='Asia/Shanghai' date '+%Y-%m-%d %H:%M:%S %Z')"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT

json_escape() { sed 's/\\/\\\\/g; s/"/\\"/g'; }

echo "== [${NOW}] 开始更新 EPG =="

{
  echo '{'
  echo "  \"updated_at\": \"${NOW}\","
  echo '  "files": ['
} > "${INDEX_FILE}"

first=1

for entry in ${SOURCES}; do
  FILE="${entry%%|*}"
  URL="${entry##*|}"
  TMP_FILE="${TMP_DIR}/${FILE}"
  DEST_FILE="${EPG_DIR}/${FILE}"

  echo "-- 拉取 ${FILE} <- ${URL}"

  # 1) 下载；失败则跳过、保留旧文件
  if ! curl -fsSL --connect-timeout 10 --max-time 40 -o "${TMP_FILE}" "${URL}"; then
    echo "   ! 下载失败，保留旧文件：${DEST_FILE}"
    continue
  fi

  # 2) 校验：必须是 gzip，且解压后是含频道的 XMLTV
  if ! gzip -t "${TMP_FILE}" 2>/dev/null; then
    echo "   ! 不是有效的 gzip，保留旧文件：${DEST_FILE}"
    continue
  fi
  CH_COUNT="$(gzip -dc "${TMP_FILE}" 2>/dev/null | grep -c '<channel ' || true)"
  if [ -z "${CH_COUNT}" ] || [ "${CH_COUNT}" -lt 1 ]; then
    echo "   ! 解压后未发现频道，保留旧文件：${DEST_FILE}"
    continue
  fi

  # 3) 校验通过，覆盖到仓库
  mv -f "${TMP_FILE}" "${DEST_FILE}"
  SIZE="$(stat -c '%s' "${DEST_FILE}")"
  echo "   OK 频道数=${CH_COUNT} 大小=${SIZE} 字节"

  # 4) 追加写 index.json
  [ "${first}" -eq 1 ] || echo ',' >> "${INDEX_FILE}"
  first=0
  {
    echo '    {'
    echo "      \"name\": \"${FILE}\","
    echo "      \"channels\": ${CH_COUNT},"
    echo "      \"size_bytes\": ${SIZE},"
    echo "      \"source\": \"$(echo "${URL}" | json_escape)\""
    echo '    }'
  } >> "${INDEX_FILE}"
done

{
  echo '  ]'
  echo '}'
} >> "${INDEX_FILE}"

echo "== index.json 已生成：${INDEX_FILE} =="
cat "${INDEX_FILE}"

# 只要脚本正常跑完即返回 0；个别上游失败已由“保留旧文件”兜底
exit 0
