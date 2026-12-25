#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用 51zmt 的节目单（工作流里已镜像为 epg/epg_51zmt.xml.gz）补上游 e.xml 没有的付费/轮播频道。

上游 fanmingming/live 的 e.xml 主打央视+卫视，风云足球、兵器科技、世界地理、老故事、
第一剧场这些付费频道以及中国教育1/2/4台它都不收录；51zmt 那份反而齐全，只是名字写法
不同（中国教育-1 vs 中国教育1台）。这里按 ALIAS 表逐个接过来。

规则：
- 只补"目标里没有这个频道"或"它的节目已经全部过期（覆盖终点早于此刻）"的；
- 51zmt 的日期同样不可靠，按"最晚开播日"为锚点平移到今天，保证从今天开始连续；
- 只写 <title>，不留简介（original 里也没有）。

用法: fill-51zmt.py 目标.xml 源.xml|源.xml.gz
"""
import datetime as dt
import gzip
import os
import re
import sys

# 目标频道 id（= 直播源里的名字）  <-  51zmt 里的 display-name
ALIAS = {
    "中国教育-1": "中国教育1台",
    "中国教育-2": "中国教育2台",
    "中国教育-4": "中国教育4台",
    "哈哈炫动": "哈哈炫动",
    "风云足球": "风云足球",
    "高尔夫网球": "高尔夫网球",
    "央视台球": "央视台球",
    "兵器科技": "兵器科技",
    "世界地理": "世界地理",
    "老故事": "老故事",
    "第一剧场": "第一剧场",
    "风云音乐": "风云音乐",
    "汽摩": "汽摩",
    "怀旧剧场": "怀旧剧场",
    "女性时尚": "女性时尚",
    "文物宝库": "文物宝库",
    "武术世界": "武术世界",
    "环球奇观": "环球奇观",
    "国学频道": "国学",
}


def read_any(path):
    if path.endswith(".gz"):
        with gzip.open(path, "rt", encoding="utf-8", errors="replace") as f:
            return f.read()
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def strip_channel(text, cid):
    q = re.escape(cid)
    text = re.sub(r'\s*<channel id="%s">.*?</channel>' % q, "", text, flags=re.S)
    text = re.sub(r'\s*<programme\b[^>]*channel="%s".*?</programme>' % q, "", text, flags=re.S)
    return text


def main(dst_xml, src_xml):
    target = read_any(dst_xml)
    source = read_any(src_xml)

    cover = {}
    for m in re.finditer(r'<programme\b([^>]*)>', target):
        a = m.group(1)
        c = re.search(r'channel="([^"]+)"', a)
        e = re.search(r'stop="(\d{14})', a)
        if c and e:
            cover[c.group(1)] = max(cover.get(c.group(1), ""), e.group(1))

    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).replace(tzinfo=None)
    nowkey = now.strftime("%Y%m%d%H%M%S")
    today = now.date()

    # 源：display-name -> id（同名取第一个）
    src_id = {}
    for m in re.finditer(r'<channel id="([^"]+)">(.*?)</channel>', source, re.S):
        dn = re.search(r'<display-name[^>]*>([^<]*)</display-name>', m.group(2))
        if dn:
            src_id.setdefault(dn.group(1).strip(), m.group(1))

    progs_by = {}
    for m in re.finditer(r'<programme\b([^>]*)>(.*?)</programme>', source, re.S):
        a, inner = m.group(1), m.group(2)
        c = re.search(r'channel="([^"]+)"', a)
        s = re.search(r'start="(\d{14})', a)
        e = re.search(r'stop="(\d{14})', a)
        title = re.search(r'<title[^>]*>.*?</title>', inner, re.S)
        if not (c and s and e and title):
            continue
        progs_by.setdefault(c.group(1), []).append(
            (dt.datetime.strptime(s.group(1), "%Y%m%d%H%M%S"),
             dt.datetime.strptime(e.group(1), "%Y%m%d%H%M%S"), title.group(0)))

    blocks, added, skipped = [], [], []
    for target_id, src_name in ALIAS.items():
        if cover.get(target_id, "") >= nowkey:
            skipped.append("%s(已有节目)" % target_id)
            continue
        sid = src_id.get(src_name)
        rows = progs_by.get(sid) if sid else None
        if not rows:
            skipped.append("%s(源里没有)" % target_id)
            continue
        # 以源里最早的一天为锚点平移到今天：源若已是今天+明天就平移 0 天，
        # 若还是昨天+今天则整体后移一天，两种情况都能得到“今天起连续”的排期。
        shift = today - min(r[0] for r in rows).date()
        # 平移后已经结束的（源里带的昨天）直接丢掉，只留今天起的
        kept = [(s + shift, e + shift, ti) for s, e, ti in rows if e + shift > now]
        if not kept:
            skipped.append("%s(平移后无有效节目)" % target_id)
            continue
        rows = [(s - shift, e - shift, ti) for s, e, ti in kept]  # 换回源时间基准
        target = strip_channel(target, target_id)
        dn = "\n".join('    <display-name lang="zh">%s</display-name>' % esc(n)
                       for n in dict.fromkeys([target_id, src_name]))
        blocks.append('  <channel id="%s">\n%s\n  </channel>' % (target_id, dn))
        for s, e, title in sorted(rows):
            blocks.append('  <programme start="%s +0800" stop="%s +0800" channel="%s">\n    %s\n  </programme>'
                          % ((s + shift).strftime("%Y%m%d%H%M%S"),
                             (e + shift).strftime("%Y%m%d%H%M%S"), target_id, title))
        added.append("%s(%d条)" % (target_id, len(kept)))

    if not blocks:
        print("没有需要补的频道")
        return 0

    idx = target.rfind("</tv>")
    if idx < 0:
        print("目标文件缺少 </tv>，未修改")
        return 1
    out = target[:idx] + "\n".join(blocks) + "\n" + target[idx:]
    tmp = dst_xml + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(out)
    os.replace(tmp, dst_xml)
    print("从 51zmt 补入 %d 个频道：%s" % (len(added), "、".join(added)))
    if skipped:
        print("  跳过 %d 个：" % len(skipped) + "、".join(skipped[:8]) + ("..." if len(skipped) > 8 else ""))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("用法: fill-51zmt.py 目标.xml 源.xml(.gz)")
    sys.exit(main(sys.argv[1], sys.argv[2]))
