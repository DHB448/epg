#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""让每个频道的节目单都覆盖"现在 → 明天"，两件事：

A. 顺延：整个台的数据停在过去几天（上游停更），整体平移到今天/明天；
B. 续一天：数据只排到今天 24:00 的台（CHC 影迷电影这类），
   把最后一天的时间表原样复制到次日，避免第二天早上全空。

原则与用户一致：宁可顺延也不空着；已有明天数据的不动。

用法: roll-forward.py in.xml out.xml
"""
import sys
import copy
import datetime as dt
import xml.etree.ElementTree as ET

TZ = "+0800"


def parse(s):
    try:
        return dt.datetime.strptime((s or "")[:14], "%Y%m%d%H%M%S")
    except Exception:
        return None


def fmt(d):
    return d.strftime("%Y%m%d%H%M%S") + " " + TZ


def main(src, dst):
    tree = ET.parse(src)
    root = tree.getroot()
    today = dt.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    need = today + dt.timedelta(days=1, hours=6)      # 目标：覆盖到明天 06:00

    per = {}
    for p in root.findall("programme"):
        per.setdefault(p.get("channel"), []).append(p)

    shifted, extended = [], []
    for cid, progs in per.items():
        rows = [(parse(p.get("start")), parse(p.get("stop")), p) for p in progs]
        rows = [r for r in rows if r[0] and r[1]]
        if not rows:
            continue
        last_start = max(r[0] for r in rows)
        last_stop = max(r[1] for r in rows)

        # A. 整体顺延：最晚一天早于今天
        if last_start.date() < today.date():
            delta = dt.timedelta(days=(today.date() + dt.timedelta(days=1) - last_start.date()).days)
            kept = 0
            for s, e, p in rows:
                ns, ne = s + delta, e + delta
                if ne <= today:
                    root.remove(p)
                    continue
                p.set("start", fmt(ns))
                p.set("stop", fmt(ne))
                kept += 1
            shifted.append("%s(+%d天,%d条)" % (cid, delta.days, kept))
            rows = [(parse(p.get("start")), parse(p.get("stop")), p) for p in progs]
            rows = [r for r in rows if r[0] and r[1]]
            if not rows:
                continue
            last_start = max(r[0] for r in rows)
            last_stop = max(r[1] for r in rows)

        # B. 续一天：还差明天早上
        if last_stop >= need:
            continue
        day = last_start.date()
        same_day = [r for r in rows if r[0].date() == day]
        if not same_day:
            continue
        added = 0
        for s, e, p in same_day:
            ns, ne = s + dt.timedelta(days=1), e + dt.timedelta(days=1)
            if ne <= dt.datetime.now():
                continue
            q = copy.deepcopy(p)
            q.set("start", fmt(ns))
            q.set("stop", fmt(ne))
            root.append(q)
            added += 1
        if added:
            extended.append("%s(+%d条)" % (cid, added))

    tree.write(dst, encoding="utf-8", xml_declaration=True)
    print("顺延 %d 个：%s" % (len(shifted), "、".join(shifted) or "无"))
    print("续一天 %d 个：%s" % (len(extended), "、".join(extended) or "无"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
