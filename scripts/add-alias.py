#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
给指定频道补挂别名 display-name。

起因：CCTV16、CCTV4中文国际欧洲/美洲 在酷9里不显示节目单，节目其实都在，
只是各家源对这些台的名字写法不统一（CCTV-16 / CCTV16奥林匹克 / CCTV4欧洲 …）。
酷9 认 display-name，这里把常见写法都挂上，命中概率就高。

幂等：已存在的别名跳过；只加 display-name，不复制节目。
用法: add-alias.py 目标.xml
"""
import os
import re
import sys

ALIASES = {
    "CCTV16": ["CCTV-16", "CCTV16奥林匹克", "CCTV16 奥林匹克", "奥林匹克频道",
               "CCTV16HD", "CCTV16高清", "CCTV16奥林匹克HD"],
    "CCTV4中文国际欧洲": ["CCTV4欧洲", "CCTV-4欧洲", "CCTV-4 欧洲", "CCTV4EUO",
                          "CCTV4中文国际欧洲HD", "CCTV4欧洲HD", "中文国际欧洲"],
    "CCTV4中文国际美洲": ["CCTV4美洲", "CCTV-4美洲", "CCTV-4 美洲", "CCTV4AME",
                          "CCTV4中文国际美洲HD", "CCTV4美洲HD", "中文国际美洲"],
}


def main(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()

    added = []
    for cid, names in ALIASES.items():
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
    print("补挂别名：" + "、".join(added))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("用法: add-alias.py 目标.xml")
    sys.exit(main(sys.argv[1]))
