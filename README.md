# EPG 定时同步（GitHub Actions 托管运行）

每天自动拉取上游公开 XMLTV 电子节目单，校验频道数后提交回本仓库，并可选镜像回 Gitee 仓库。定时任务跑在 GitHub 托管 Runner 上，不需要自己的常开电脑、NAS 或软路由。

## 定时

- 工作流：`.github/workflows/epg-sync.yml`
- 触发：每天北京时间 **05:00**（GitHub cron 用 UTC，对应 `0 21 * * *`）；定时可能延迟几分钟到几十分钟。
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
- `https://raw.githubusercontent.com/DHB448/epg/main/epg/epg_cn.xml.gz`（89 频道（含 4K），约 2 天预告）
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
scripts/sync-to-gitee.sh          # 可选：镜像回写 Gitee 仓库
epg/epg_cn.xml.gz                 # 节目单基线快照（之后由工作流更新）
epg/epg_51zmt.xml.gz
epg/index.json                    # 更新时间、频道数、大小、来源
```
