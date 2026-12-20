#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重测并生成央视/卫视直播源（live/cctv_satellite.m3u 与 .txt）

用法：
    python3 scripts/build_playlist.py [--out live] [--per-channel 2]
只依赖 Python 标准库。判定标准：能取到 m3u8 -> 取第一个分片 -> 分片真能下载到 >2KB 字节。
"""
import argparse, json, os, subprocess, sys, urllib.request
import concurrent.futures as cf

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
BFGD = "http://120.76.248.139/live/bfgd/{}.m3u8"


def b(n):
    return BFGD.format(4200000000 + n)


# 频道名, 显示名, 候选地址（按优先级）
CHANNELS = [
    ("CCTV1", "CCTV-1 综合", [b(484), b(488), b(489), b(201)]),
    ("CCTV2", "CCTV-2 财经", [b(61)]),
    ("CCTV3", "CCTV-3 综艺", [b(62)]),
    ("CCTV4", "CCTV-4 中文国际", [b(63)]),
    ("CCTV5", "CCTV-5 体育", [b(64)]),
    ("CCTV5+", "CCTV-5+ 体育赛事", [b(246)]),
    ("CCTV6", "CCTV-6 电影", [b(65)]),
    ("CCTV7", "CCTV-7 国防军事", [b(127)]),
    ("CCTV8", "CCTV-8 电视剧", [b(66)]),
    ("CCTV9", "CCTV-9 纪录", [b(128)]),
    ("CCTV10", "CCTV-10 科教", [b(129)]),
    ("CCTV11", "CCTV-11 戏曲", [b(130)]),
    ("CCTV12", "CCTV-12 社会与法", [b(131)]),
    ("CCTV13", "CCTV-13 新闻", [b(67)]),
    ("CCTV14", "CCTV-14 少儿", [b(132)]),
    ("CCTV15", "CCTV-15 音乐", [b(133)]),
    ("CCTV17", "CCTV-17 农业农村", [b(204)]),
    ("湖南卫视", "湖南卫视", [b(86)]),
    ("湖北卫视", "湖北卫视", [b(102)]),
    ("东方卫视", "东方卫视", [b(93)]),
    ("浙江卫视", "浙江卫视", [b(94), "https://ali-m-l.cztv.com/channels/lantian/channel001/1080p.m3u8"]),
    ("江苏卫视", "江苏卫视", [b(85)]),
    ("北京卫视", "北京卫视", [b(83)]),
    ("安徽卫视", "安徽卫视", [b(96)]),
    ("山东卫视", "山东卫视", [b(99)]),
    ("广东卫视", "广东卫视", [b(92)]),
    ("深圳卫视", "深圳卫视", [b(100)]),
    ("天津卫视", "天津卫视", [b(84)]),
    ("重庆卫视", "重庆卫视", [b(107)]),
    ("四川卫视", "四川卫视", [b(103)]),
    ("河南卫视", "河南卫视", [b(339), b(104)]),
    ("河北卫视", "河北卫视", [b(108)]),
    ("江西卫视", "江西卫视", [b(98)]),
    ("东南卫视", "东南卫视", [b(483)]),
    ("辽宁卫视", "辽宁卫视", [b(58)]),
    ("吉林卫视", "吉林卫视", [b(97)]),
    ("黑龙江卫视", "黑龙江卫视", [b(95)]),
    ("山西卫视", "山西卫视", [b(109)]),
    ("陕西卫视", "陕西卫视", [b(512), b(114)]),
    ("甘肃卫视", "甘肃卫视", [b(119)]),
    ("青海卫视", "青海卫视", [b(111)]),
    ("宁夏卫视", "宁夏卫视", [b(118)]),
    ("新疆卫视", "新疆卫视", [b(150)]),
    ("西藏卫视", "西藏卫视", [b(121)]),
    ("内蒙古卫视", "内蒙古卫视", [b(110)]),
    ("云南卫视", "云南卫视", [b(482), b(115)]),
    ("贵州卫视", "贵州卫视", [b(101)]),
    ("广西卫视", "广西卫视", [b(116)]),
    ("海南卫视", "海南卫视", [b(473)]),
    ("延边卫视", "延边卫视", [b(117)]),
    ("农林卫视", "农林卫视", [b(122)]),
    ("兵团卫视", "兵团卫视", [b(124)]),
    ("凤凰中文", "凤凰中文", ["http://43.152.224.209/qctv.fengshows.cn/live/0701pcc72.flv"]),
    ("凤凰资讯", "凤凰资讯", ["http://43.152.224.209/qctv.fengshows.cn/live/0701pin72.flv"]),
    ("凤凰香港", "凤凰香港", ["http://43.152.224.209/qctv.fengshows.cn/live/0701phk72.flv"]),
]


def http(url, rng=None, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    if rng:
        req.add_header("Range", rng)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


def check(url):
    try:
        if url.endswith(".flv"):
            out = subprocess.run(["curl", "-s", "-o", os.devnull, "-w", "%{size_download}",
                                  "--max-time", "10", "-A", UA, url],
                                 capture_output=True, text=True).stdout.strip()
            sz = int(out or 0)
            return sz > 8000, f"flv {sz}B"
        _, body = http(url, "bytes=0-65535", 7)
        txt = body.decode("utf-8", "ignore")
        segs = [l.strip() for l in txt.splitlines() if l.strip().startswith("http")]
        if not segs and "#EXT-X-STREAM-INF" in txt:
            m3 = [l.strip() for l in txt.splitlines() if l.strip() and not l.startswith("#")]
            if m3:
                _, body = http(m3[0], "bytes=0-65535", 7)
                segs = [l.strip() for l in body.decode("utf-8", "ignore").splitlines()
                        if l.strip().startswith("http")]
        if not segs:
            return False, "no-seg"
        st, seg = http(segs[0], "bytes=0-65535", 8)
        return (st in (200, 206) and len(seg) > 2000), f"seg {len(seg)}B"
    except Exception as e:
        return False, str(e)[:40]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="live")
    ap.add_argument("--per-channel", type=int, default=2)
    ap.add_argument("--concurrency", type=int, default=16)
    args = ap.parse_args()

    jobs = [(k, d, u) for k, d, urls in CHANNELS for u in urls]
    print(f"待测 {len(jobs)} 条地址…")
    alive = {}
    with cf.ThreadPoolExecutor(max_workers=args.concurrency) as ex:
        futs = {ex.submit(check, u): (k, d, u) for k, d, u in jobs}
        for f in cf.as_completed(futs):
            k, d, u = futs[f]
            ok, note = f.result()
            if ok:
                alive.setdefault(k, []).append((d, u))
            else:
                print(f"  ✗ {k}: {note}")

    # 安全阀：可用频道太少（比如机房出口被墙）时直接失败，不覆盖已有列表
    if len(alive) < 20:
        print(f"🛑 仅 {len(alive)} 个频道可用，低于 20 个的安全下限，本次不写入文件")
        sys.exit(1)

    os.makedirs(args.out, exist_ok=True)
    m3u = ['#EXTM3U x-tvg-url="http://epg.51zmt.top:8000/e.xml"']
    txt = ["央视频道,#genre#"]
    stat = {}
    keep = {k: [u for _, u in v][:args.per_channel] for k, v in alive.items()}

    for k, d, _ in CHANNELS:
        if k not in keep:
            continue
        grp = "央视频道" if k.startswith("CCTV") else ("凤凰频道" if k.startswith("凤凰") else "卫视频道")
        for u in keep[k]:
            m3u.append(f'#EXTINF:-1 tvg-id="{k}" tvg-name="{d}" '
                       f'tvg-logo="https://live.fanmingming.cn/tv/{k}.png" group-title="{grp}",{d}')
            m3u.append(u)
        stat[d] = len(keep[k])

    for k, d, _ in CHANNELS:
        if k.startswith("CCTV") and k in keep:
            for u in keep[k]:
                txt.append(f"{d},{u}")
    txt += ["", "卫视频道,#genre#"]
    for k, d, _ in CHANNELS:
        if not k.startswith(("CCTV", "凤凰")) and k in keep:
            for u in keep[k]:
                txt.append(f"{d},{u}")
    txt += ["", "凤凰频道,#genre#"]
    for k, d, _ in CHANNELS:
        if k.startswith("凤凰") and k in keep:
            for u in keep[k]:
                txt.append(f"{d},{u}")

    with open(os.path.join(args.out, "cctv_satellite.m3u"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(m3u) + "\n")
    with open(os.path.join(args.out, "cctv_satellite.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(txt) + "\n")
    with open(os.path.join(args.out, "stats.json"), "w", encoding="utf-8") as f:
        json.dump(stat, f, ensure_ascii=False, indent=1)
    print(f"完成：{len(stat)} 个频道 / {sum(stat.values())} 条地址")


if __name__ == "__main__":
    main()
