#!/usr/bin/env bash
# =============================================================================
# 拉取上游公开 XMLTV EPG -> 按白名单裁剪 -> 写入 epg/
#
# 与旧版的两处关键差异：
#   1) 主源换成 fanmingming/live 的 e.xml。它的 channel id 本来就是 CCTV1、
#      CCTV13 这种标准名，和直播源里的 tvg-id 天然对齐；旧源 epg.pw 的 id 是
#      539634 这种数字，永远匹配不上，节目单会全是“精彩节目”，回看也取不到时间。
#   2) 同时产出未压缩的 epg_cn.xml。酷9 对 .gz 支持不稳，有 .xml 才能直接读。
#
# 只更新工作区文件，不做 git 提交（提交由 GitHub Actions 工作流完成）。
# 任一步失败都保留上一次的旧文件，不会把节目单清空；脚本正常跑完返回 0。
# =============================================================================
set -u

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EPG_DIR="${REPO_ROOT}/epg"
INDEX_FILE="${EPG_DIR}/index.json"
WHITELIST="${REPO_ROOT}/scripts/channels.txt"
mkdir -p "${EPG_DIR}"

MAIN_URL="https://raw.githubusercontent.com/fanmingming/live/main/e.xml"
BACKUP_URL="http://epg.51zmt.top:8000/e.xml.gz"

NOW="$(TZ='Asia/Shanghai' date '+%Y-%m-%d %H:%M:%S %Z')"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT

echo "== [${NOW}] 开始更新 EPG =="

# ---------- 1. 主源：拉取 + 裁剪 ----------
RAW="${TMP_DIR}/raw"
SLIM="${TMP_DIR}/slim.xml"
MAIN_OK=0

echo "-- 拉取主源 <- ${MAIN_URL}"
if curl -fsSL --connect-timeout 15 --max-time 120 -o "${RAW}" "${MAIN_URL}"; then
  # 上游可能直接返回 gzip 字节，也可能返回明文 XML
  if gzip -t "${RAW}" 2>/dev/null; then
    gzip -dc "${RAW}" > "${TMP_DIR}/raw.xml" 2>/dev/null || true
  else
    cp -f "${RAW}" "${TMP_DIR}/raw.xml"
  fi

  if [ -s "${TMP_DIR}/raw.xml" ] && head -c 200 "${TMP_DIR}/raw.xml" | grep -q '<tv'; then
    TOTAL="$(grep -c '<channel id=' "${TMP_DIR}/raw.xml" || true)"
    echo "   上游频道数=${TOTAL}"
    if python3 "${REPO_ROOT}/scripts/slim-epg.py" "${TMP_DIR}/raw.xml" "${WHITELIST}" "${SLIM}"; then
      CH="$(grep -c '<channel id=' "${SLIM}" || true)"
      if [ "${CH:-0}" -gt 0 ]; then
        cp -f "${SLIM}" "${EPG_DIR}/epg_cn.xml"
        gzip -9 -c "${SLIM}" > "${EPG_DIR}/epg_cn.xml.gz"
        MAIN_OK=1
        echo "   OK 输出 epg_cn.xml（${CH} 频道）"
      fi
    fi
  else
    echo "   ! 主源内容不是有效 XMLTV"
  fi
else
  echo "   ! 主源下载失败"
fi

[ "${MAIN_OK}" -eq 1 ] || echo "   ! 主源未更新，保留上一次的 epg_cn.xml / .gz"

# ---------- 2. 备用源：不裁剪，原样保存 ----------
echo "-- 拉取备用源 <- ${BACKUP_URL}"
if curl -fsSL --connect-timeout 15 --max-time 60 -o "${TMP_DIR}/b.gz" "${BACKUP_URL}" && gzip -t "${TMP_DIR}/b.gz" 2>/dev/null; then
  BCH="$(gzip -dc "${TMP_DIR}/b.gz" 2>/dev/null | grep -c '<channel ' || true)"
  if [ "${BCH:-0}" -gt 0 ]; then
    mv -f "${TMP_DIR}/b.gz" "${EPG_DIR}/epg_51zmt.xml.gz"
    echo "   OK epg_51zmt.xml.gz（${BCH} 频道）"
  else
    echo "   ! 备用源无频道，保留旧文件"
  fi
else
  echo "   ! 备用源失败，保留旧文件"
fi

# ---------- 3. 生成 index.json ----------
{
  echo '{'
  echo "  \"updated_at\": \"${NOW}\","
  echo '  "files": ['
  first=1
  for f in epg_cn.xml epg_cn.xml.gz epg_51zmt.xml.gz; do
    p="${EPG_DIR}/${f}"
    [ -f "${p}" ] || continue
    size="$(stat -c '%s' "${p}")"
    case "${f}" in
      *.gz) ch="$(gzip -dc "${p}" 2>/dev/null | grep -c '<channel id=' || true)" ;;
      *)    ch="$(grep -c '<channel id=' "${p}" || true)" ;;
    esac
    ch="$(printf '%s' "${ch}" | head -1 | tr -cd '0-9')"
    [ -n "${ch}" ] || ch=0
    [ "${first}" -eq 1 ] || echo ','
    first=0
    printf '    { "name": "%s", "channels": %s, "size_bytes": %s }' "${f}" "${ch:-0}" "${size}"
  done
  echo
  echo '  ]'
  echo '}'
} > "${INDEX_FILE}"

echo "== index.json =="
cat "${INDEX_FILE}"
exit 0
