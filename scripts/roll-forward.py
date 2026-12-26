#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把节目单停留在过去的频道整体顺延，使其覆盖"今天+明天"。
只处理最晚节目日期早于今天的频道：shift = (明天 - 最晚日期) 天，
顺延后丢弃已经结束的节目。上游某台停更时不再出现空白。
用法: python3 roll-forward.py in.xml out.xml
"""
import sys, datetime as dt
import xml.etree.ElementTree as ET

TZ = "+0800"


def parse_start(s):
    s = (s or "").strip()
    core = s[:14]
    try:
        return dt.datetime.strptime(core, "%Y%m%d%H%M%S")
    except Exception:
        return None


def main(src, dst):
    tree = ET.parse(src)
    root = tree.getroot()
    today = dt.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    tomorrow_end = today + dt.timedelta(days=2)
    per = {}
    for p in root.findall("programme"):
        per.setdefault(p.get("channel"), []).append(p)

    shifted = []
    for cid, progs in per.items():
        starts = [parse_start(p.get("start")) for p in progs]
        starts = [s for s in starts if s]
        last = max(starts).date() if starts else None
        if not last or last >= today.date():
            continue                      # 已经有今天及以后的数据，不动
        shift_days = (today.date() + dt.timedelta(days=1) - last).days
        delta = dt.timedelta(days=shift_days)
        kept = 0
        for p in list(progs):
            s = parse_start(p.get("start")); e = parse_start(p.get("stop"))
            if not s or not e:
                continue
            ns, ne = s + delta, e + delta
            if ne <= today:               # 顺延后已结束的丢弃
                root.remove(p)
                continue
            p.set("start", ns.strftime("%Y%m%d%H%M%S") + " " + TZ)
            p.set("stop", ne.strftime("%Y%m%d%H%M%S") + " " + TZ)
            kept += 1
        shifted.append("%s(+%d天,%d条)" % (cid, shift_days, kept))

    tree.write(dst, encoding="utf-8", xml_declaration=True)
    print("顺延 %d 个频道：%s" % (len(shifted), "、".join(shifted) if shifted else "无"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
