#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把完整节目单压成"瘦身版"，给解析不了大文件（5MB / 上百频道 / 带长简介）的播放器用。

做法：
- 每个频道只留 id 与 display-name；
- 每条节目只留 <title>，去掉上游带的超长 <desc>（这是体积的大头）、<icon>、<category>；
- 时间窗默认 今天往前 6 小时 到 之后 2 天，避免把整周排期都塞进去。

体积参考：完整 5.1MB / 28413 条 → 瘦身 870KB / 5836 条（gz 72KB），频道数不变。

用法: make-lite.py 输入.xml 输出.xml
可选环境变量：
  LITE_DAYS=2      往后保留几天
  LITE_PAST_HOURS=6 往前保留几小时
"""
import datetime as dt
import gzip
import os
import re
import sys


def main(src, dst):
    days = float(os.environ.get("LITE_DAYS", "2"))
    past = float(os.environ.get("LITE_PAST_HOURS", "6"))
    with open(src, "r", encoding="utf-8", errors="replace") as f:
        t = f.read()

    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).replace(tzinfo=None)
    lo = (now - dt.timedelta(hours=past)).strftime("%Y%m%d%H%M%S")
    hi = (now + dt.timedelta(days=days)).strftime("%Y%m%d%H%M%S")

    chans = re.findall(r'<channel id="([^"]+)">(.*?)</channel>', t, re.S)
    by_ch = {}
    for attrs, inner in re.findall(r'<programme\b([^>]*)>(.*?)</programme>', t, re.S):
        m = re.search(r'start="(\d{14})', attrs)
        c = re.search(r'channel="([^"]+)"', attrs)
        title = re.search(r'<title[^>]*>.*?</title>', inner, re.S)
        if not (m and c and title):
            continue
        if not (lo <= m.group(1) <= hi):
            continue
        attr = re.sub(r"\s+", " ", attrs).strip()
        by_ch.setdefault(c.group(1), []).append(
            '<programme %s>%s</programme>' % (attr, title.group(0)))

    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<tv generator-info-name="hb-mobile-lite">']
    nch = nprog = 0
    for cid, inner in chans:
        if cid not in by_ch:
            continue
        dn = "".join(re.findall(r'<display-name[^>]*>[^<]*</display-name>', inner))
        out.append('<channel id="%s">%s</channel>' % (cid, dn))
        out += sorted(by_ch[cid], key=lambda x: re.search(r'start="(\d{14})', x).group(1))
        nch += 1
        nprog += len(by_ch[cid])
    out.append("</tv>")

    body = "\n".join(out) + "\n"
    tmp = dst + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(body)
    os.replace(tmp, dst)
    print("瘦身版：%d 频道 / %d 条 / %.0f KB（窗口 %s ~ %s）"
          % (nch, nprog, len(body.encode()) / 1024, lo, hi))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("用法: make-lite.py 输入.xml 输出.xml")
    sys.exit(main(sys.argv[1], sys.argv[2]))
