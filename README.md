# EPG 定时同步（GitHub Actions 托管运行）

每天自动拉取上游公开 XMLTV 电子节目单，校验频道数后提交回本仓库，并可选镜像回 Gitee 仓库。定时任务跑在 GitHub 托管 Runner 上，不需要自己的常开电脑、NAS 或软路由。

## 定时

- 工作流：`.github/workflows/epg-sync.yml`
- 触发：每天北京时间 **05:00 和 17:00**（GitHub cron 用 UTC，对应 `0 21,9 * * *`）。GitHub 的定时经常延迟 3~5 小时，所以地面频道排期会按日历往后顺延一天，避免早上打开是空的。
- 也可在仓库 **Actions → epg-sync → Run workflow** 手动立即跑一次。

## 必须配置的秘密（Secret）

仓库 **Settings → Secrets and variables → Actions → New repository secret**：

| 名称 | 值 | 是否必填 |
|---|---|---|
| `GITEE_TOKEN` | 你的 Gitee 私人令牌（勾选 `projects` 权限） | 可选。不配置则只把节目单存在 GitHub，不回写 Gitee |

> 令牌只存在 GitHub 秘密里，不写进仓库任何公开文件。`GITEE_USER` 已在工作流里写死为 `the-cold-wind-howls`，无需另配。

## 节目单链接（填进 IPTV 播放器的 EPG 设置）

以仓库默认分支为准（GitHub 新建仓库通常是 `main`；若你的是 `master`，把链接里的 `main` 改成 `master`）：

GitHub（备用，国内访问可能偏慢）：
- `https://raw.githubusercontent.com/DHB448/epg/main/epg/epg_cn.xml.gz`（98 频道，含 4K 与湖北地面频道，约 2 天预告）
- `https://raw.githubusercontent.com/DHB448/epg/main/epg/epg_51zmt.xml.gz`（100 频道，约 2 天预告）

Gitee（国内直连，推荐）：
- `https://gitee.com/the-cold-wind-howls/epg/raw/master/epg/epg_cn.xml.gz`
- `https://gitee.com/the-cold-wind-howls/epg/raw/master/epg/epg_51zmt.xml.gz`

## 4K / 超高清频道

上游公开源基本只有 `CCTV4K`，卫视 4K 台没有独立节目单。本仓库的做法是：裁剪完成后由
`scripts/add-4k.py` 把**与高清台同播的 4K 台**复制出来——直接用对应高清台的节目单。

| 4K 频道 | 取节目单的台 |
|---|---|
| CCTV-4K / CCTV4K | CCTV4K（独立节目单，两个写法都保留） |
| 湖南 / 浙江 / 江苏 / 东方 / 广东 / 深圳 / 山东 / 四川卫视4K | 对应的 xx卫视 高清 |
| 北京卫视4k | 北京卫视 |

脚本是**幂等**的：已存在的 4K id 会跳过，重复跑不会重复追加；写文件走"临时文件 + 原子替换"，
中途出错不会把已有节目单写坏；该步骤失败只报警告，不会影响当次裁剪结果。

新增 4K 台时，在 `add-4k.py` 的 `DEFAULT_MAP` 里加一行 `("高清台", "4K台名")` 即可，
名字要和直播源里写的完全一致（`4K` / `4k` 两种写法都已自动挂成别名，取其一即可）。

## 湖北 / 武汉地面频道

上游 e.xml 只有「湖北卫视」，市县级地面频道一个都没有。以下 9 个台由 `scripts/add-local-epg.py`
向老张 EPG（`epg.51zmt.top`）逐台取**当天 + 次日**，写进同一份 `epg_cn.xml`：

| 仓库里的频道名 | 实际取数的台名 |
|---|---|
| 湖北综合 / 湖北垄上 / 湖北影视 / 湖北教育 | 同名 |
| 湖北经视 | 湖北经济（经视直播、深夜剧场等经视编排） |
| 武汉新闻综合 | 武汉新闻 |
| 武汉科技生活 | 武汉科技 |
| 武汉电视剧 / 武汉教育 | 同名 |

- **湖北公共新闻、湖北生活、武汉文体**：老张那边只有"精彩节目-暂未提供节目预告信息"占位，属于没有节目单，脚本会跳过、不写占位。
- **排期只有一套**：老张对这批地面台的 `date` 参数基本无效，同一个台取 23/24/25/26 号返回的标题序列完全一致。所以脚本把这套排期按日历往后顺延，填满「今天 + 明天」——宁可次日略有出入，也不让频道因为当天数据过期而变成空白。
- 容错：单个台取不到（超时／被限流返回空 body／有效节目少于 5 条）就保留原有内容，不会删掉已经有的节目。
- 老张接口有频率限制，脚本默认每次请求间隔 2.5 秒，并在空返回时退避重试；整轮约 1 分钟。
- 想加别的地面台：在 `add-local-epg.py` 的 `DEFAULT_MAP` 里加一行 `("仓库频道名", "取数台名")`；频道名要和直播源一致。

## 瘦身版（解析不了大文件时用）

完整版 `epg_cn.xml` 是 5MB / 98 频道 / 2.8 万条，部分播放器（尤其老安卓盒子、酷9 某些版本）
会报"解析出错"。所以额外产出一份瘦身版：**频道数不变，去掉上游的超长简介，只留今天往前 6 小时到之后 2 天**，
体积 850KB（gz 73KB）。

- `https://raw.githubusercontent.com/DHB448/epg/main/epg/epg_lite.xml`
- `https://raw.githubusercontent.com/DHB448/epg/main/epg/epg_lite.xml.gz`

判断是"文件太大"还是"地址/格式错"，可以先用 7KB 的自检文件试：
`https://raw.githubusercontent.com/DHB448/epg/main/epg/test.xml`（4 个频道各 12 条）
能显示 → 地址没问题，是体积问题，换瘦身版；也报错 → 是地址或播放器不认这个格式。

## 说明与注意

- EPG 按**频道名字**匹配：需要播放器直播源里的频道名与节目单中的频道名一致，才会显示预告。
- 若播放器不认 `.gz` 压缩格式、节目单空白，需改用同一份节目的未压缩 `.xml` 地址。
- 仓库只保存公开的节目预告文本，不保存直播流；仅供个人测试研究使用，勿对外分发商用。
- 上游为第三方公开源，稳定性不由本仓库保证；个别上游失败时会保留上一次的旧文件，不会清空节目单。

## 文件结构

```
.github/workflows/epg-sync.yml   # 定时工作流
scripts/update-epg.sh            # 下载、校验、生成 index.json
scripts/add-4k.py                # 复制同播高清台，补出 4K 频道
scripts/add-local-epg.py         # 向老张 EPG 补湖北/武汉地面频道
scripts/sync-to-gitee.sh          # 可选：镜像回写 Gitee 仓库
epg/epg_cn.xml.gz                 # 节目单基线快照（之后由工作流更新）
epg/epg_lite.xml(.gz)             # 瘦身版：无简介、2 天窗口
epg/epg_51zmt.xml.gz
epg/index.json                    # 更新时间、频道数、大小、来源
```
