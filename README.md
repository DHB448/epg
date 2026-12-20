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

### 例外：上海东方系 7 台（唯一实测可回看）

2026-12-20 找到并经实测确认：`8.138.7.223` 上的 `5gtv.php` 会把 `playseek` 转发给上海百视通（BESTV）的时移接口
`.../mnf.m3u8?starttime=<epoch>&endtime=<epoch>`，是真正的服务端回看。

| 项目 | 实测值 |
|---|---|
| 频道 | 上海新闻综合、东方财经、第一财经、生活时尚、金色学堂、游戏风云、法治天地 |
| 可追深度 | 3h / 24h / 48h / 72h / 96h / 144h / 168h / **192h** 全部返回 200 且有真实分片（4~5.6 MB/10s） |
| 回看分片 | 200，约 3.5~4.5 Mbps |
| 直播 | 7 个频道全部 200 |

订阅：`https://raw.githubusercontent.com/DHB448/epg/main/live/catchup_shanghai.m3u`
配套轻量 EPG：`https://raw.githubusercontent.com/DHB448/epg/main/epg/epg_shanghai7.xml.gz`（只含这 7 台，5 KB，避免加载 8 MB 全量）

注意三点：
1. 这是第三方公益代理，转发的令牌是共享的，**短时间密集请求会 403**（过几分钟自愈）。别拿它做压力测试。
2. 播放器必须支持 `catchup="append"` + `catchup-source` 模板（TiviMate、Perfect Player、DIYP 等认；影视仓是否认需实测）。
3. 央视、卫视**全表 1932 条无一支持回看**——包括 `k.php`（跳转后 403）、`cdn6.bkpcp.top`（404）、成都 `cditv.php`（回看请求返回的是广告片）。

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
