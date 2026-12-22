#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用 EPG 生成「静态档位」回看清单，产出 epg/hb-catchup.m3u

为什么要有这个东西：
  湖北移动 ztecdn 的时移只认 starttime/endtime，而且把时间当 UTC 解释，
  北京时间必须减 8 小时。酷9 的 catchup 占位符做不了减法，所以做了两条腿：
    1) 主路：本地 hbyd.js 脚本，把酷9 传来的 playseek 减 8 小时（点节目单就能回看）
    2) 兜底：本脚本生成的这份 m3u，时间写死在地址里，不依赖 EPG、不依赖脚本，
       点哪条播哪条，节目单挂掉也能用
  两个都用同一套频道码表 scripts/tv-codes.txt。

用法：
  python3 scripts/gen-catchup-m3u.py <epg.xml> <tv-codes.txt> <输出.m3u> [epg公开地址]
"""
import re
import sys
from datetime import datetime, timedelta

# 每天取这些时刻所在的节目（本地时间）
TARGETS = ["0830", "1200", "1500", "1900", "2000", "2100"]
DAYS_BACK = 6          # 今天 + 往前 6 天 = 7 天
CDN = "http://ztecdn.hb.chinamobile.com:6060/170000001115/UmaiCHAN{code}/index.m3u8?m3u8_level=2"
DEFAULT_EPG_URL = "https://gh-proxy.com/https://raw.githubusercontent.com/DHB448/epg/main/epg/epg_cn.xml"


def parse_codes(path):
    """台名|频道码"""
    codes = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "|" not in line:
            continue
        name, code = line.split("|", 1)
        name, code = name.strip(), code.strip()
        if name and code:
            codes.append((name, code))
    return codes


def parse_epg(path):
    """返回 {channel_id: [(start14, stop14, title), ...]}，时间均为北京时间"""
    text = open(path, encoding="utf-8", errors="replace").read()
    progs = {}
    for block in re.findall(r"<programme\b[^>]*>.*?</programme>", text, re.S):
        ch = re.search(r'channel="([^"]+)"', block)
        st = re.search(r'start="(\d{14})', block)
        sp = re.search(r'stop="(\d{14})', block)
        ti = re.search(r"<title[^>]*>(.*?)</title>", block)
        if not (ch and st and sp):
            continue
        progs.setdefault(ch.group(1), []).append(
            (st.group(1), sp.group(1), (ti.group(1).strip() if ti else ""))
        )
    return progs


def to_utc(dt):
    """本地时间 -> CDN 认的 UTC 写法：20261220T110000.00Z"""
    return (dt - timedelta(hours=8)).strftime("%Y%m%dT%H%M%S") + ".00Z"


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    epg_path, codes_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    epg_url = sys.argv[4] if len(sys.argv) > 4 else DEFAULT_EPG_URL

    codes = parse_codes(codes_path)
    progs = parse_epg(epg_path)
    now = datetime.now()

    days = [(now - timedelta(days=i)).strftime("%Y%m%d") for i in range(DAYS_BACK, -1, -1)]

    lines = [
        '#EXTM3U x-tvg-url="%s"' % epg_url,
        "# 湖北移动 可回看（静态档位版）最近 %d 天" % (DAYS_BACK + 1),
        "# 每台每天 6 个关键档，条目名就是「台名 日期 时间 节目名」，点哪个播哪个",
        "# 时间已按 CDN 规则减 8 小时（UTC）；本文件由 gen-catchup-m3u.py 自动生成",
        "# 生成时间：%s" % now.strftime("%Y-%m-%d %H:%M"),
    ]

    count = 0
    for day in days:
        for name, code in codes:
            used = set()
            for tg in TARGETS:
                want = day + tg + "00"
                for st, sp, title in progs.get(name, []):
                    if not (st <= want < sp) or (st, sp) in used:
                        continue
                    used.add((st, sp))
                    try:
                        start = datetime.strptime(st, "%Y%m%d%H%M%S")
                        stop = datetime.strptime(sp, "%Y%m%d%H%M%S")
                    except ValueError:
                        break
                    if start >= now:
                        break
                    # 还没播完的只截到「现在 - 5 分钟」
                    cap = now - timedelta(minutes=5)
                    if stop > cap:
                        stop = cap
                    if stop <= start:
                        break
                    title = title.replace(",", " ").replace('"', "")[:16]
                    lines.append(
                        '#EXTINF:-1 tvg-id="%s" tvg-name="%s" group-title="%s %s",%s %s %s'
                        % (name, name, name, start.strftime("%m-%d"), name,
                           start.strftime("%m-%d %H:%M"), title)
                    )
                    lines.append(
                        CDN.format(code=code)
                        + "&starttime=%s&endtime=%s" % (to_utc(start), to_utc(stop))
                    )
                    count += 1
                    break

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print("生成 %s：%d 台 / %d 条 / %d 天" % (out_path, len(codes), count, len(days)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
