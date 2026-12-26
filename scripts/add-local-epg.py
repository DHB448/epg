#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把上游 e.xml 没有的省级/城市台补进已裁剪的 XMLTV（数据源：老张 EPG diyp 接口）。

上游 fanmingming/live e.xml 只有「湖北卫视」，湖北综合、湖北经视、武汉新闻综合
这类地面频道没有；这里按频道逐个向 http://epg.51zmt.top:8000/api/diyp/ 取排期。

关于日期：老张对这批地面台的 date 参数基本无效——同一个台取 23/24/25/26 号，
返回的标题序列完全一致，等于只给一套"当天排期"。而 GitHub 的定时任务常延迟
3~5 小时，如果只写一天，第二天早上打开就是空的。所以这里的做法是：
把这套排期按日历往后顺延，填满 EPG_DAYS 天（默认今天+明天）。
宁可次日略有出入，也不让频道空着。

设计要点：
- 幂等：同 id 的 channel / programme 先删后写，重复跑不会叠加。
- 容错：单个频道取不到（空 body = 被限流、超时、全是"暂未提供"占位）就保留原样，
  绝不删掉已有节目；整体失败也不写文件。
- 原子写：先写 .tmp 再替换，中途出错不会把节目单写坏。

用法: add-local-epg.py 输入.xml 输出.xml
可选环境变量：
  EPG_DAYS=2                 填几天（从今天算）
  LOCAL_EPG_MAP="A:B,C:D"    覆盖默认映射（仓库 id:老张台名）
  LOCAL_EPG_SLEEP=2.5        每次请求间隔秒数（老张有频率限制）
"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

API = "http://epg.51zmt.top:8000/api/diyp/"

# 仓库里的频道 id（= 直播源里的名字）  <-  老张 EPG 的台名
DEFAULT_MAP = [
    ("湖北综合", "湖北综合"),
    ("湖北经视", "湖北经济"),      # 老张库里叫"湖北经济"，节目是经视直播、深夜剧场的经视编排
    ("湖北垄上", "湖北垄上"),
    ("湖北影视", "湖北影视"),
    ("湖北教育", "湖北教育"),
    ("武汉新闻综合", "武汉新闻"),
    ("武汉科技生活", "武汉科技"),
    ("武汉电视剧", "武汉电视剧"),
    ("武汉教育", "武汉教育"),
    ("CHC家庭影院", "CHC家庭电影"),   # 上游 e.xml 自 12-25 起断供，改从老张取（那边叫"CHC家庭电影"）
    ("CCTV4中文国际欧洲", "CCTV4EUO"),   # 上游 e.xml 没有，老张叫 CCTV4EUO
    ("CCTV4中文国际美洲", "CCTV4AME"),
    ("生活时尚", "生活时尚"),          # 上游/51zmt 全量都没有，只有 diyp 单台接口有编排
    ("嘉佳卡通", "嘉佳卡通"),
    # 上海/广东地面与付费台：id 直接用直播源里的写法，保证酷9 按名能对上
    ("广东珠江", "珠江频道"),          # 老张库里叫"珠江频道"
    ("大湾区卫视", "大湾区卫视"),
    ("上海东方影视", "东方影视"),
    ("上海第一财经", "第一财经"),
    ("CCTV发现之旅", "发现之旅"),      # 老张库里叫"发现之旅"
    ("CCTV中学生", "中学生"),          # 老张库里叫"中学生"
    ("上海五星体育", "五星体育频道"),   # 老张库里叫"五星体育频道"
    ("广东影视", "广东影视"),          # 广东影视频道，老张库里叫"广东影视"
]

PLACEHOLDER = "暂未提供"
MIN_REAL = 5


def load_map():
    env = os.environ.get("LOCAL_EPG_MAP", "").strip()
    if not env:
        return DEFAULT_MAP
    out = []
    for item in env.split(","):
        item = item.strip()
        if not item:
            continue
        cid, _, name = item.partition(":")
        if cid and name:
            out.append((cid.strip(), name.strip()))
    return out or DEFAULT_MAP


def clean_title(t):
    t = re.sub(r"\s*--.*$", "", t or "").strip()
    t = re.sub(r"<[^>]*>", "", t).strip()          # 去掉 <br /> 之类的 HTML 残留
    t = t.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
    t = re.sub(r"<[^>]*>", "", t).strip()
    t = re.sub(r"\s{2,}", " ", t)
    return t or "节目"


def fetch(name, date):
    q = urllib.parse.urlencode({"ch": name, "date": date})
    req = urllib.request.Request(API + "?" + q)
    req.add_header("User-Agent", "Mozilla/5.0")
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            return resp.read().decode("utf-8", "replace")
    except Exception as e:
        print("  取 %s %s 失败：%r" % (name, date, e))
        return ""


def fetch_day(name, date, sleep, tries=2):
    for i in range(tries):
        body = fetch(name, date)
        if body.strip():
            try:
                data = json.loads(body).get("epg_data") or []
            except Exception:
                data = []
            if data:
                return data
        if i + 1 < tries:
            time.sleep(max(sleep, 1) * 3)
    return []


def to_rows(data):
    """返回 [(HH, MM, 时长分钟, 标题)]，与日期无关，方便按天平移。"""
    out = []
    for it in data:
        try:
            sh, sm = int(it["start"][:2]), int(it["start"][3:5])
            eh, em = int(it["end"][:2]), int(it["end"][3:5])
        except Exception:
            continue
        dur = (eh * 60 + em) - (sh * 60 + sm)
        if dur <= 0:
            dur += 24 * 60
        out.append((sh, sm, dur, clean_title(it.get("title"))))
    return out


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def strip_channel(text, cid):
    q = re.escape(cid)
    text = re.sub(r'\s*<channel id="%s">.*?</channel>' % q, "", text, flags=re.S)
    text = re.sub(r'\s*<programme\b[^>]*channel="%s".*?</programme>' % q, "", text, flags=re.S)
    return text


def main(src, dst):
    days = int(os.environ.get("EPG_DAYS", "2"))
    sleep = float(os.environ.get("LOCAL_EPG_SLEEP", "2.5"))
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
    dates = [today + dt.timedelta(days=i) for i in range(days)]

    with open(src, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    if "</tv>" not in text:
        print("输入文件缺少 </tv>，未做任何修改")
        return 1

    added, kept, replicated = [], [], []
    blocks = []
    for cid, name in load_map():
        got = {}
        for d in dates:
            rows = to_rows(fetch_day(name, d.strftime("%Y%m%d"), sleep))
            time.sleep(sleep)
            if rows:
                got[d] = rows
        if not got:
            kept.append("%s(取不到)" % cid)
            continue
        base_day = min(got)
        base = got[base_day]
        if len([r for r in base if PLACEHOLDER not in r[3]]) < MIN_REAL:
            kept.append("%s(无数据)" % cid)
            continue

        progs = []
        for d in dates:
            rows = got.get(d)
            if rows is None:                 # 那天没取到：用基线平移
                rows = base
                replicated.append("%s+%s" % (cid, (d - base_day).days))
            for sh, sm, dur, title in rows:
                s = dt.datetime.combine(d, dt.time(sh, sm))
                e = s + dt.timedelta(minutes=dur)
                progs.append((s, e, title))

        text = strip_channel(text, cid)
        dn = "\n".join('    <display-name lang="zh">%s</display-name>' % esc(n)
                       for n in dict.fromkeys([cid, name]))
        blocks.append('  <channel id="%s">\n%s\n  </channel>' % (cid, dn))
        for s, e, title in sorted(progs):
            blocks.append(
                '  <programme start="%s +0800" stop="%s +0800" channel="%s">\n'
                '    <title lang="zh">%s</title>\n  </programme>'
                % (s.strftime("%Y%m%d%H%M%S"), e.strftime("%Y%m%d%H%M%S"), cid, esc(title)))
        added.append("%s(%d条/%d天)" % (cid, len(progs), days))

    if not blocks:
        print("没有取到任何地面频道节目单，文件未改动")
        return 0

    idx = text.rfind("</tv>")
    out = text[:idx] + "\n".join(blocks) + "\n" + text[idx:]
    tmp = dst + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(out)
    os.replace(tmp, dst)

    print("补充地面频道 %d 个：%s" % (len(added), "、".join(added)))
    if replicated:
        print("  上游只给同一套排期，已按日历顺延：%d 个台·天" % len(replicated))
    if kept:
        print("  未补（保留原状）：" + "、".join(kept))
    print("频道总数 %d、节目 %d 条" % (out.count("<channel id="), out.count("<programme ")))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("用法: add-local-epg.py 输入.xml 输出.xml")
    sys.exit(main(sys.argv[1], sys.argv[2]))
