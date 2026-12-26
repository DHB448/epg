#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
给频道补挂别名 display-name，解决酷9按名字匹配不到节目单的问题。

两类来源：
1) 央视各频道的“带后缀”写法：直播源里常见 "CCTV-1综合" "CCTV-5+体育赛事" 这种
   （m3u 里 tvg-name 带引号的那种），而 EPG 里 id 是 CCTV1，名字对不上就不显示节目单。
   这里给每个 CCTV 台自动挂 三种写法：CCTV-1 / CCTV-1综合 / CCTV1综合。
2) 特殊台的杂乱写法：CCTV16（CCTV-16、CCTV16奥林匹克…）、
   CCTV4中文国际欧洲/美洲（CCTV4欧洲、CCTV4EUO…）。

幂等：已存在的别名跳过；只加 display-name，不复制节目。
用法: add-alias.py 目标.xml
"""
import os
import re
import sys

# 央视各台的官方中文后缀（与直播源里的写法一致）
CCTV_CN = {
    "CCTV1": "综合",
    "CCTV2": "财经",
    "CCTV3": "综艺",
    "CCTV4": "中文国际",
    "CCTV5": "体育",
    "CCTV5+": "体育赛事",
    "CCTV6": "电影",
    "CCTV7": "国防军事",
    "CCTV8": "电视剧",
    "CCTV9": "纪录",
    "CCTV10": "科教",
    "CCTV11": "戏曲",
    "CCTV12": "社会与法",
    "CCTV13": "新闻",
    "CCTV14": "少儿",
    "CCTV15": "音乐",
    "CCTV17": "农业农村",
    # 个别源写成“农业”，一并挂上
}

EXTRA = {
    "CCTV17": ["CCTV-17农业", "CCTV17农业"],
    "CCTV4": ["CCTV-4 中文国际"],
    # 直播源里 CCTV16 常写成 "CCTV-16奥林匹克"（连字符+中文），必须单独挂
    "CCTV16": ["CCTV-16", "CCTV-16奥林匹克", "CCTV16奥林匹克", "CCTV16 奥林匹克",
               "CCTV-16 奥林匹克", "奥林匹克频道", "CCTV16HD", "CCTV16高清",
               "CCTV-16HD", "CCTV16奥林匹克HD"],
    "CCTV4中文国际欧洲": ["CCTV-4中文国际欧洲", "CCTV4欧洲", "CCTV-4欧洲", "CCTV-4 欧洲",
                          "CCTV4EUO", "CCTV4中文国际欧洲HD", "CCTV-4中文国际欧洲HD",
                          "CCTV4欧洲HD", "中文国际欧洲"],
    "CCTV4中文国际美洲": ["CCTV-4中文国际美洲", "CCTV4美洲", "CCTV-4美洲", "CCTV-4 美洲",
                          "CCTV4AME", "CCTV4中文国际美洲HD", "CCTV-4中文国际美洲HD",
                          "CCTV4美洲HD", "中文国际美洲"],
    # 51zmt 补进来的付费台，源里带 CCTV 前缀
    "老故事": ["CCTV老故事", "CCTV-老故事"],
    # 直播源里写"广东影视频道"
    "广东影视": ["广东影视频道", "广东影视HD", "广东影视频道HD"],
    # 百视通增值台：上游无节目单，先挂常见写法，等有源时自动对上
    "卡酷少儿": ["卡酷少儿", "卡酷卡通", "北京卡酷少儿", "卡酷少儿卫视"],
    "优漫卡通": ["优漫卡通", "优漫卡通卫视", "江苏优漫卡通"],
    "金鹰卡通": ["金鹰卡通", "金鹰卡通卫视", "湖南金鹰卡通"],
    "哈哈炫动": ["哈哈炫动", "哈哈炫动卫视"],
    # 直播源里 CHC 常见带“频道/高清/连字符”写法
    "CHC影迷电影": ["CHC影迷电影频道", "CHC-影迷电影", "CHC 影迷电影", "CHC影迷",
                    "CHC影迷电影HD", "CHC影迷电影高清"],
    "CHC动作电影": ["CHC动作电影频道", "CHC-动作电影", "CHC动作", "CHC动作电影HD"],
    "CHC家庭影院": ["CHC家庭影院频道", "CHC-家庭影院", "CHC家庭电影", "CHC家庭影院HD"],
}


def build_aliases():
    table = {}
    for cid, cn in CCTV_CN.items():
        hyphen = cid.replace("CCTV", "CCTV-")
        table[cid] = [hyphen, hyphen + cn, cid + cn]
    for cid, names in EXTRA.items():
        table.setdefault(cid, [])
        for n in names:
            if n not in table[cid]:
                table[cid].append(n)
    return table


def main(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()

    added = []
    for cid, names in build_aliases().items():
        m = re.search(r'<channel id="%s">(.*?)</channel>' % re.escape(cid), text, re.S)
        if not m:
            continue
        block = m.group(0)
        exist = set(re.findall(r"<display-name[^>]*>([^<]*)</display-name>", block))
        want = [n for n in names if n not in exist and n != cid]
        if not want:
            continue
        extra = "\n".join('    <display-name lang="zh">%s</display-name>' % n for n in want)
        newblock = block.replace("</channel>", extra + "\n  </channel>", 1)
        text = text.replace(block, newblock, 1)
        added.append("%s+%d" % (cid, len(want)))

    if not added:
        print("别名都已存在，无需改动")
        return 0
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)
    print("补挂别名 %d 个频道：%s" % (len(added), "、".join(added)))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("用法: add-alias.py 目标.xml")
    sys.exit(main(sys.argv[1]))
