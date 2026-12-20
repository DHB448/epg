# 央视/卫视 直播源重测生成器（Windows，免装 Python，用系统自带 curl.exe）
# 用法： powershell -ExecutionPolicy Bypass -File scripts\build_playlist.ps1
# 判定：HTTP 200/206 且 m3u8 里含 #EXTINF（真实媒体列表）即为可用；FLV 看下载字节数。
param(
  [string]$Root = (Split-Path -Parent $PSScriptRoot),
  [int]$PerChannel = 2
)
$ErrorActionPreference = 'SilentlyContinue'
$UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36'
$BF = 'http://120.76.248.139/live/bfgd/{0}.m3u8'
function B([int]$n) { $BF -f (4200000000 + $n) }

# 频道表： 键|显示名|候选地址(分号分隔)，@Bn@ 表示 bfgd 编号 n
$table = @'
CCTV1|CCTV-1 综合|@B484@;@B488@;@B489@
CCTV2|CCTV-2 财经|@B61@
CCTV3|CCTV-3 综艺|@B62@
CCTV4|CCTV-4 中文国际|@B63@
CCTV5|CCTV-5 体育|@B64@
CCTV5+|CCTV-5+ 体育赛事|@B246@
CCTV6|CCTV-6 电影|@B65@
CCTV7|CCTV-7 国防军事|@B127@
CCTV8|CCTV-8 电视剧|@B66@
CCTV9|CCTV-9 纪录|@B128@
CCTV10|CCTV-10 科教|@B129@
CCTV11|CCTV-11 戏曲|@B130@
CCTV12|CCTV-12 社会与法|@B131@
CCTV13|CCTV-13 新闻|@B67@
CCTV14|CCTV-14 少儿|@B132@
CCTV15|CCTV-15 音乐|@B133@
CCTV17|CCTV-17 农业农村|@B204@
湖南卫视|湖南卫视|@B86@
湖北卫视|湖北卫视|@B102@
东方卫视|东方卫视|@B93@
浙江卫视|浙江卫视|@B94@
江苏卫视|江苏卫视|@B85@
北京卫视|北京卫视|@B83@
安徽卫视|安徽卫视|@B96@
山东卫视|山东卫视|@B99@
广东卫视|广东卫视|@B92@
深圳卫视|深圳卫视|@B100@
天津卫视|天津卫视|@B84@
重庆卫视|重庆卫视|@B107@
四川卫视|四川卫视|@B103@
河南卫视|河南卫视|@B339@;@B104@
河北卫视|河北卫视|@B108@
江西卫视|江西卫视|@B98@
东南卫视|东南卫视|@B483@
辽宁卫视|辽宁卫视|@B58@
吉林卫视|吉林卫视|@B97@
黑龙江卫视|黑龙江卫视|@B95@
山西卫视|山西卫视|@B109@
陕西卫视|陕西卫视|@B512@;@B114@
甘肃卫视|甘肃卫视|@B119@
青海卫视|青海卫视|@B111@
宁夏卫视|宁夏卫视|@B118@
新疆卫视|新疆卫视|@B150@
西藏卫视|西藏卫视|@B121@
内蒙古卫视|内蒙古卫视|@B110@
云南卫视|云南卫视|@B482@;@B115@
贵州卫视|贵州卫视|@B101@
广西卫视|广西卫视|@B116@
海南卫视|海南卫视|@B473@
延边卫视|延边卫视|@B117@
农林卫视|农林卫视|@B122@
兵团卫视|兵团卫视|@B124@
凤凰中文|凤凰中文|http://43.152.224.209/qctv.fengshows.cn/live/0701pcc72.flv
凤凰资讯|凤凰资讯|http://43.152.224.209/qctv.fengshows.cn/live/0701pin72.flv
凤凰香港|凤凰香港|http://43.152.224.209/qctv.fengshows.cn/live/0701phk72.flv
'@

function Test-Stream([string]$u) {
  if ($u -like '*.flv') {
    $o = (& curl.exe -s -o NUL -w '%{size_download}' --max-time 10 -A $UA $u 2>$null) -join ''
    $sz = 0; [void][int]::TryParse(($o -replace '\D', ''), [ref]$sz)
    return ($sz -gt 8000)
  }
  $o = (& curl.exe -s -o NUL -w '%{http_code}' --max-time 8 -A $UA $u 2>$null) -join ''
  if ($o -notmatch '^20[06]') { return $false }
  $body = (& curl.exe -s --max-time 8 -A $UA $u 2>$null) -join "`n"
  return ($body -match '#EXTINF')
}

$map = [ordered]@{}
$lists = @{}
foreach ($line in ($table -split "`r?`n")) {
  if (-not $line.Trim()) { continue }
  $p = $line.Split('|')
  $key = $p[0].Trim(); $disp = $p[1].Trim()
  $map[$key] = $disp
  $arr = @()
  foreach ($piece in $p[2].Split(';')) {
    $t = $piece.Trim()
    if ($t -match '^@B(\d+)@$') { $arr += (B ([int]$Matches[1])) } elseif ($t) { $arr += $t }
  }
  $lists[$key] = $arr
}

$alive = [ordered]@{}
$n = 0
foreach ($key in $map.Keys) {
  $n++
  Write-Progress -Activity '重测直播源' -Status "$key ($n/$($map.Count))" -PercentComplete ($n * 100 / $map.Count)
  $got = @()
  foreach ($u in $lists[$key]) {
    if ($got.Count -ge $PerChannel) { break }
    if (Test-Stream $u) { $got += $u } else { Write-Host ("  剔除 {0}: {1}" -f $map[$key], $u) }
  }
  if ($got.Count) { $alive[$key] = $got }
}
Write-Progress -Activity '重测直播源' -Completed

# 安全阀：可用频道太少时直接退出，不覆盖已有列表
if ($alive.Count -lt 20) {
  Write-Host "🛑 仅 $($alive.Count) 个频道可用，低于 20 个的安全下限，本次不写入文件"
  exit 1
}

$outDir = Join-Path $Root 'live'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

$m3u = New-Object System.Collections.Generic.List[string]
$m3u.Add('#EXTM3U x-tvg-url="http://epg.51zmt.top:8000/e.xml"')
$linesCctv = New-Object System.Collections.Generic.List[string]
$linesSat = New-Object System.Collections.Generic.List[string]
$linesPhx = New-Object System.Collections.Generic.List[string]
$stat = [ordered]@{}

foreach ($key in $alive.Keys) {
  $disp = $map[$key]
  $grp = '卫视频道'
  if ($key -like 'CCTV*') { $grp = '央视频道' } elseif ($key -like '凤凰*') { $grp = '凤凰频道' }
  foreach ($u in $alive[$key]) {
    $m3u.Add(('#EXTINF:-1 tvg-id="{0}" tvg-name="{1}" tvg-logo="https://live.fanmingming.cn/tv/{0}.png" group-title="{2}",{1}' -f $key, $disp, $grp))
    $m3u.Add($u)
    $l = "$disp,$u"
    if ($key -like 'CCTV*') { $linesCctv.Add($l) } elseif ($key -like '凤凰*') { $linesPhx.Add($l) } else { $linesSat.Add($l) }
  }
  $stat[$disp] = $alive[$key].Count
}

$enc = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText((Join-Path $outDir 'cctv_satellite.m3u'), (($m3u -join "`n") + "`n"), $enc)
$all = @('央视频道,#genre#') + @($linesCctv) + @('') + @('卫视频道,#genre#') + @($linesSat) + @('') + @('凤凰频道,#genre#') + @($linesPhx)
[System.IO.File]::WriteAllText((Join-Path $outDir 'cctv_satellite.txt'), (($all -join "`n") + "`n"), $enc)
[System.IO.File]::WriteAllText((Join-Path $outDir 'stats.json'), ($stat | ConvertTo-Json), $enc)
$total = 0; foreach ($v in $stat.Values) { $total += $v }
Write-Host "完成：$($stat.Count) 个频道 / $total 条地址 -> $outDir"
