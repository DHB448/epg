#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
按频道白名单裁剪 XMLTV，并把频道 id 统一成清单里的 tvg-id。

为什么需要两步：
1) 裁剪：上游 700+ 频道（含大量付费台、轮播），全量未压缩近 8MB，播放器解析慢
   甚至超时；清单只用得到一百来个。
2) 改名：上游 id 与清单 tvg-id 未必一字不差（CCTV4K vs CCTV-4K、CCTV4欧洲 vs
   CCTV4中文国际欧洲）。这里做精确 -> 归一化 -> 包含 三级匹配，命中后把 channel
   id 与 programme 的 channel 引用都改成清单里的名字，播放器才能严格对上。

白名单每行一个频道名（= m3u 的 tvg-id），# 开头注释。
用法: slim-epg.py 输入.xml 白名单.txt 输出.xml
"""
import re
import sys
import html


def norm(s: str) -> str:
    """归一化：去空白、连字符、全角括号，字母转大写。"""
    s = html.unescape(s or "")
    s = re.sub(r"[\s\-‐−–—_·（）()「」\[\]]", "", s)
    return s.upper()


def load_whitelist(path: str):
    ids = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and line not in ids:
                ids.append(line)
    return ids


def main(src: str, wl: str, dst: str) -> None:
    want = load_whitelist(wl)
    if not want:
        raise SystemExit("白名单为空")

    with open(src, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()

    # 源里每个 channel 的 id / 归一化 id / display-name
    src_ch = []
    for m in re.finditer(r'<channel id="([^"]+)">(.*?)</channel>', text, re.S):
        cid, body = m.group(1), m.group(2)
        dm = re.search(r"<display-name[^>]*>(.*?)</display-name>", body, re.S)
        dn = dm.group(1).strip() if dm else ""
        src_ch.append((cid, norm(cid), dn, norm(dn)))

    used_src = set()
    name_map = {}  # 清单名 -> 源 channel id
    unmatched = []

    # 一级：精确 id
    id_set = {c[0] for c in src_ch}
    for w in want:
        if w in id_set:
            name_map[w] = w
            used_src.add(w)

    # 二级：归一化相等；三级：display-name 双向包含（取最长匹配）
    for w in want:
        if w in name_map:
            continue
        nw = norm(w)
        hit = next((c for c in src_ch if c[1] == nw and c[0] not in used_src), None)
        if not hit:
            cands = [c for c in src_ch
                     if c[0] not in used_src
                     and (nw and (nw in c[3] or c[3] in nw))]
            if cands:
                hit = max(cands, key=lambda c: len(c[3]))
        if hit:
            name_map[w] = hit[0]
            used_src.add(hit[0])
        else:
            unmatched.append(w)

    if not name_map:
        raise SystemExit("白名单与节目单无任何交集，放弃裁剪")

    src2name = {v: k for k, v in name_map.items()}

    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<tv generator-info-name="hb-mobile-slim" source="fanmingming/live e.xml">']

    seen = set()
    for m in re.finditer(r'<channel id="([^"]+)">.*?</channel>', text, re.S):
        cid = m.group(1)
        new = src2name.get(cid)
        if not new or new in seen:
            continue
        seen.add(new)
        block = m.group(0)
        block = block.replace(f'id="{cid}"', f'id="{new}"', 1)
        if f">{new}</display-name>" not in block:
            block = block.replace("</channel>",
                                  f'    <display-name lang="zh">{new}</display-name>\n\t</channel>',
                                  1)
        out.append(block)

    n = 0
    for m in re.finditer(r'<programme\b[^>]*channel="([^"]+)"[^>]*>.*?</programme>', text, re.S):
        new = src2name.get(m.group(1))
        if not new:
            continue
        block = m.group(0)
        block = re.sub(r'channel="[^"]+"', f'channel="{new}"', block, count=1)
        out.append(block)
        n += 1

    out.append("</tv>")
    with open(dst, "w", encoding="utf-8") as f:
        f.write("\n".join(out))

    print(f"清单 {len(want)}，命中 {len(name_map)}，节目 {n} 条，未命中 {len(unmatched)}")
    if unmatched:
        print("  未命中：" + "、".join(unmatched[:25]) + ("..." if len(unmatched) > 25 else ""))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("用法: slim-epg.py 输入.xml 白名单.txt 输出.xml")
    main(sys.argv[1], sys.argv[2], sys.argv[3])
