# DHB448/epg

EPG 数据 + 央视/卫视直播源，两条线各自自动更新。

## 一、直播源（本机实测可用）

订阅地址（影视仓 / TVBox 用 txt）：

```
https://raw.githubusercontent.com/DHB448/epg/main/live/cctv_satellite.txt
```

m3u 播放器（TiviMate / Kodi 等）：

```
https://raw.githubusercontent.com/DHB448/epg/main/live/cctv_satellite.m3u
```

当前状态：**55 个频道 / 56 条地址**，全部在武汉移动宽带下逐条实测可播。

| 分组 | 数量 | 覆盖 |
|---|---|---|
| 央视频道 | 17 | CCTV-1~15、CCTV-5+、CCTV-17 |
| 卫视频道 | 35 | 湖北、湖南、东方、浙江、江苏、北京、天津、重庆、四川、河南、陕西、云南、新疆、兵团、延边、农林等 |
| 凤凰频道 | 3 | 凤凰中文 / 凤凰资讯 / 凤凰香港 |

暂缺：CCTV-16 奥林匹克、CCTV-4K、大湾区卫视、珠江卫视（公网没找到验得过的地址）。

### 这些地址为什么能通

央视和大部分卫视走**北方广电的公网 CDN**：`http://120.76.248.139/live/bfgd/<programid>.m3u8`。
编号固定，完整对照见 `live/bfgd_map.json`（122 个频道）。常用几个：

| 频道 | 编号 | 频道 | 编号 |
|---|---|---|---|
| CCTV-1 | 4200000484 | CCTV-13 | 4200000067 |
| CCTV-2 | 4200000061 | CCTV-14 | 4200000132 |
| CCTV-5 | 4200000064 | CCTV-15 | 4200000133 |
| CCTV-8 | 4200000066 | CCTV-17 | 4200000204 |

## 二、回看：公开源做不到（实测结论）

不是没找对地方，是机制问题。在本机（武汉移动，出口 117.154.91.178）实测：

| 测什么 | 样本 | 结果 |
|---|---|---|
| 公开聚合列表 | 560 条央视卫视地址 | 145 条能播直播 |
| 这 145 条逐条加 `?playseek=前一天20:00-20:10` | 145 条 | 全部忽略参数，返回的仍是直播 |
| tsfile 平台（4 个） | starttime/endtime、playseek 三种格式 | 全部忽略 |
| 北京移动 otttv（IPv6） | 3 个频道 | 302 后 403，按 IP 归属放行 |
| 湖南移动 tvgslb | 3 个频道 | 跨省超时 |
| 湖北移动旧单播 39.135.253.x | 多个频道 | 403 / 404，全废 |

结论：**回看是运营商账号的功能，不是源的属性**。m3u 里写 `catchup="append"` 只是给播放器的声明，服务端不认。
想回看只能用咪咕视频会员、央视影音/央视网，或电信/广电的 IPTV 机顶盒。

## 三、自动更新

- `scripts/build_playlist.py` / `scripts/build_playlist.ps1`（Windows 免装 Python，用系统 curl）
- `.github/workflows/live-update.yml`：每天北京时间 06:10 重测一遍并提交
- 本机手动跑：`powershell -ExecutionPolicy Bypass -File scripts\build_playlist.ps1`（约 75 秒）

判定标准：HTTP 200/206 且 m3u8 内含 `#EXTINF`（真实媒体列表）；FLV 看下载字节数。每个频道最多保留 2 条地址。

安全阀：可用频道少于 20 个时脚本直接退出、不写文件，避免网络异常或 CDN 抖动把已有列表覆盖成残缺版本。

## 四、EPG

- `epg/epg_51zmt.xml.gz`、`epg/epg_cn.xml.gz`、`epg/index.json`
- 由 `.github/workflows/epg-sync.yml` 定时同步
- 列表默认 EPG：`http://epg.51zmt.top:8000/e.xml`
