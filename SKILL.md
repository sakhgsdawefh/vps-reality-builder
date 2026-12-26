---
name: vps-reality-builder
description: Use when a user wants to build, replace, or maintain a VPS self-hosted proxy ("梯子/翻墙节点/自建代理"), especially Vultr VPS + VLESS Reality + XTLS-Vision on Ubuntu, when guiding cloud VPS purchase/plan selection/Alipay payment/IP-block screening, installing or deploying Prism Browser Community to a chosen folder, wiring the node into Prism Browser or Opua fingerprint-browser environments while separating daily home proxy routing, connecting Android/iPhone phones to the VPS, or troubleshooting Reality / Prism / mobile proxy connection failures. Triggers include 搭梯子, 自建节点, 搭VPS, Vultr买服务器, Reality节点, 安装Prism, 部署Prism指纹浏览器, 指纹浏览器配代理, 手机连VPS, VPS换IP, 节点连不上.
---

# VPS Reality 自建代理全流程（购买 → 验 IP → 部署 → 本地分流 → 指纹浏览器 / 手机接入）

从真实踩坑中沉淀的标准化流程。下文代码块中的 `<SKILL_DIR>` 均指**本 SKILL.md 所在目录**（即加载本技能时 `skill` 工具报告的 Base directory，例如 `%USERPROFILE%\.agents\skills\vps-reality-builder`），执行前替换为绝对路径。

**默认目标架构**：一台 Ubuntu VPS 跑 `VLESS + Reality + xtls-rprx-vision`（443 端口），Windows 本地跑一个 Xray-core 客户端进程同时开出两组本机端口：

- **指纹浏览器专用端口**（默认 HTTP `10809` / SOCKS5 `10808`）：**所有流量 100% 走 VPS**，不直连国内站，防真实 IP 泄露。
- **日常上网分流端口**（默认 HTTP `10811` / SOCKS5 `10810`）：国外走 VPS、国内域名/IP 自动直连。配合桌面一键「开启/关闭日常外网」开关控制系统代理，与 Prism 互不干扰。
- **手机**：手机客户端直接连 VPS Reality，不经过电脑本地 Xray；电脑关机也能用。

## 关键安全与边界约束（先读再做）

1. **严禁误删有数据的 VPS**：`Destroy（销毁）` 会彻底删除实例数据并释放 IP，只在**刚买、还没装任何用户数据的空实例**且**用户明确同意换 IP** 时执行。VPS 上点 `Stop（关机）` **照常计费**，只有 `Destroy` 停止计费。
2. **改本地配置先备份**：本地 Xray 工作区（默认 `E:\dsh\rea\proxy`）的 `config\config.template.json` 和 `nodes.json` 必须先备份再改（封装脚本已自动备份，勿手动绕过覆盖）。
3. **密码与密钥最小暴露**：SSH root 密码通过临时文件 `--password-file` 传入，用完按情况删除临时密码文件；不要把密码写进命令行参数或打印到对话里。Reality `privateKey` 永不输出到终端/文档。
4. **调试完必须恢复生产配置**：服务端排障如果临时开过 `loglevel: debug/info` 或 `realitySettings.show: true`、临时放宽过 `shortIds`（加了空串 `""`），确认原因后**必须改回 `loglevel: "warning"`、`show: false`、严格 `shortIds: ["<原sid>"]`** 并重启 Xray。
5. **不擅自打开 Windows 全局系统代理给指纹浏览器**：日常系统代理只指向日常分流口（`10811`），且开关状态交由用户/明确步骤控制；Prism 环境内显式指定 HTTP `127.0.0.1:10809`，不依赖系统代理。
6. **不要修改正在运行的 Prism 配置文件来强改代理**：Prism 把环境状态放在内存，改文件会被覆盖。引导用户在软件 UI 里「编辑环境 / 代理库」改代理，或用可观察的界面操作。

## 第一步：明确当前属于哪种场景（先盘点现状，勿重复踩坑）

先跑一个快速盘点（只读）：

```powershell
# 本机 xray 进程与监听端口、系统代理状态、已有节点工作区
Get-Process -Name xray -ErrorAction SilentlyContinue | Select-Object Id,StartTime,Path
Get-NetTCPConnection -State Listen -LocalPort 10808,10809,10810,10811,7892 -ErrorAction SilentlyContinue | Select-Object LocalAddress,LocalPort,OwningProcess
Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings' | Select-Object ProxyEnable,ProxyServer
if (Test-Path 'E:\dsh\rea\proxy\config\nodes.json') { Get-Content 'E:\dsh\rea\proxy\config\nodes.json' -Raw -Encoding UTF8 }
```

- 如果这台机器已经部署过 VPS 节点，先结合第一步只读盘点的结果查看本机已有配置、节点文件与桌面快捷方式，在此基础上增量维护，**不要盲目覆盖原有节点或配置**。
- 场景 A：**从零购买/换 VPS** → 走完整阶段 1 → 2 → 3 → 4（及 5/6）。
- 场景 B：**VPS 已买好，已有 IP 和 root 密码** → 从阶段 2 的「IP 直连闸门」开始。
- 场景 C：**节点已经在跑，Prism / 日常 / 手机某一环出问题** → 跳到「排障速查」并阅读对应参考文档。

## 阶段 1：云服务器购买与支付指导（需要时）

用户还没买 VPS 或需要指导网页操作时，按 **[references/vps-purchase-and-ip-gate.md](references/vps-purchase-and-ip-gate.md)** 指导。核心点速览：

- 套餐：Vultr 选 `Cloud Compute - Shared CPU` 最低档 **`vc2-1c-1gb`（$5/月，带 IPv4）**。避开 `vc2-1c-0.5gb-v6` 这类名称带 **`-v6` 的纯 IPv6 套餐**。
- 位置：国内连接优先美西 **`Los Angeles`（洛杉矶）** 或 **`Seattle`（西雅图）**（若 LA 分到污染 IP 池，换 Seattle / Silicon Valley）。
- 系统：`Ubuntu 22.04 LTS x64`（不要默认的非 LTS 尝鲜版如 26.10，不要 Windows）。
- 费用：`Auto Backups` 默认开着会多收 `$1.00/mo`（Features Cost），关闭后确认 Summary 总价是 **`$5.00/mo`**。
- 支付：首次充 $10（支付宝）足够跑约 2 个月。**支付宝付款页机翻「比灵城」= City（城市）**；表单按钮灰掉多半是 React 默认状态未触发（重点一次 `$25` 再点回 `$10`、取消再勾上协议、名字去掉单引号 `'`、关闭浏览器自动翻译并保持英文页操作）。付款失败/卡风控时断开加速器用国内直连 IP 重新提交支付宝。

## 阶段 2：IP 直连闸门（装机前必测，别在被墙 IP 上白装）

拿到 IP 和 root 密码后，**先在本地测直连**，确认没被墙再花时间去装：

```powershell
python "<SKILL_DIR>\scripts\check_ip_reachability.py" --host <VPS_IP> --ports 22,80,443
# 若外部 check-host.net API 直连慢，可加 --proxy http://127.0.0.1:<本地可用代理端口>
```

判读结果（脚本退出码与 verdict）：
- `reachable_direct`（exit 0，22 端口 connected）→ **直连可用，进入阶段 3**。
- `ip_blocked_in_china`（exit 2：国内所有端口 timeout，但海外节点秒通、控制 IP 正常）→ **IP 被 GFW 黑洞（二手污染 IP）**。此时装任何 Reality/协议都没用（TCP 根本到不了服务器）。引导用户在 Vultr 销毁这台**空实例**换新 IP 重开，或换西雅图/硅谷机房重部署；拿到新 IP 重新跑本闸门直到 `reachable_direct`。
- `not_ready_or_firewall`（exit 3）→ VPS 还在启动中（等 1–2 分钟）或防火墙拦截，再重测。
- 注意下载工具网络：`curl.exe` **不会自动走 Windows WinINET 系统代理**；国内直连 GitHub 超时需显式加 `--proxy http://127.0.0.1:<本地代理端口>`（如当前本地 Xray 已通，可用 `http://127.0.0.1:10809`）。

## 阶段 3：服务端一键部署 VLESS + Reality（Ubuntu 22.04/24.04）

先用安全方式把密码写入临时文件（避免在命令行参数明文出现）：

```powershell
$out = Join-Path $env:USERPROFILE 'vps-reality-build'  # 或用户指定的新工作目录
New-Item -ItemType Directory -Force $out | Out-Null
# 请把 <ROOT_PASSWORD> 用单引号字面量写入，避免 $ 等特殊字符被 PowerShell 插值
[System.IO.File]::WriteAllText("$out\pw.txt", '<ROOT_PASSWORD>', [System.Text.UTF8Encoding]::new($false))

python "<SKILL_DIR>\scripts\deploy_reality.py" --host <VPS_IP> --password-file "$out\pw.txt" --name Vultr-Reality --out-dir "$out"
```

脚本自动完成（也可在脚本失败后人工分步排查）：
- 安装 `curl/unzip/openssl` 与官方 Xray-core（systemd 管理）；
- 生成 `UUID`、Reality X25519 密钥对（兼容新版 `Password (PublicKey)` 输出格式）、8 位 hex `shortId`；
- **SNI 优选**：默认优先 `dl.google.com`（实测无告警），逐个候选验证 TLS 1.3 并**只检查重启后新增的 journal 日志**，剔除触发官方告警 `Choosing ... will increase the likelihood of your server's IP being blocked by the GFW` 的伪装目标（已知 `www.microsoft.com`、`gateway.icloud.com` 在新版会告警）；
- **UFW 放行**（Vultr 全新镜像 UFW 默认 active 且只放行 22，漏放 443 会导致外网连不上）：放行 SSH 端口与 443/tcp；
- **BBR 加速**（`fq` + `bbr`）、`xray run -test` 预检、`systemctl enable` 开机自启、生产默认 `loglevel: warning`、`show: false`、严格 `shortIds`；
- 输出 `node-info.json`（含 UUID/publicKey/shortId/sni）和 `node-link.txt`（精简标准参数顺序的 `vless://` 链接，不含易引发解析兼容问题的 `headerType`）。

## 阶段 4：Windows 本地客户端接入（双通道分流 + 桌面开关 + 验收）

前提：机器已有本技能兼容的 Xray 工作区（含 `scripts\add-node.ps1 / activate.ps1 / start.ps1 / stop.ps1` 与 `config\config.template.json`，默认 `E:\dsh\rea\proxy`）。若换了一台全新 Windows 电脑没有这个工作区，先复制整套 `E:\dsh\rea\proxy`（含 `bin\xray.exe`、`bin\geoip.dat`、`bin\geosite.dat` 与 `scripts/`）到目标路径再执行。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<SKILL_DIR>\scripts\setup_local_client.ps1" `
  -LinkFile "$out\node-link.txt" -ExpectVpsIp "<VPS_IP>" -AutoStart
```

脚本会：
- 自动给 `config.template.json` 和 `nodes.json` 打时间戳备份，**幂等**写入两组入站（不重复插口）：
  - Prism 口 `10809`/`10808`：私有 IP 阻断，其余全部发往第一个出站 `proxy`（即 VPS），杜绝国内站直连泄露；
  - 日常口 `10811`/`10810`：`geosite:cn / geosite:private`、`geoip:cn / geoip:private` 走 `direct`，其余默认走 VPS；
- 导入并激活节点、重启本地 `xray.exe`（隐藏后台运行）；
- 生成 `scripts\daily-proxy-on.ps1` / `daily-proxy-off.ps1`（带 WinINet `InternetSetOption` 39/37 即时刷新，Chrome/Edge 无需重启生效）并在桌面创建/更新 4 个快捷方式：`开启日常外网（国内外自动分流）`、`关闭日常外网（恢复直连）`、`启动/停止 Prism 专用代理`；
- `-AutoStart` 在用户启动文件夹加自启（自启只跑本地端口，不改系统代理）；
- 自动调用 `verify_tunnel.ps1` 验收：Prism 口国内外 IP 都是 VPS IP；日常口国外是 VPS IP、国内是用户本地运营商 IP。

注意：`stop.ps1` 会停掉机器上的 `xray` 进程（该工作区默认独占一个 xray 进程），重跑脚本后如有 Prism 窗口开着其网络会瞬断重连，属正常。

## 阶段 4.5：一键安装 Prism Browser Community（可选步骤，用户要求装浏览器时执行）

用户还没装 Prism、或者要求把它部署到某个目录时，直接调用封装好的安装脚本（走官方 GitHub Releases 的 Windows x64 免安装 ZIP，自动 SHA-256 校验，精准落到指定目录）：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<SKILL_DIR>\scripts\install_prism.ps1" `
  -InstallDir "E:\Program Files (x86)\Prism Browser Community" -SmokeTest
```

脚本特性与安全规则：
- 默认下载最新版官方 `Prism-Browser-<ver>-windows-x64-portable.zip`，也可加 `-Version v0.4.1` 指定版本；
- 自动探测可用 GitHub 访问线路（显式 `-Proxy` > 直连 > 本地常见代理端口 `10809/10811/7890/7892` 等），不用手工处理 `curl` 不走系统代理的问题；
- **强制 SHA-256 校验**（先取 GitHub asset `digest` 字段，缺了再下 `SHA256SUMS.txt` 核对，对不上立即删包中止，绝不装来路不明包）；
- 解压主程序到目标目录根（`Prism Browser.exe`），自带内核位于 `resources\kernels\current\chrome.exe`（社区版自带 Chromium 144，无需首次联网下载内核）；
- 自动创建桌面和开始菜单 `Prism Browser Community.lnk` 快捷方式；
- 目标目录非空时**默认中止保护**，只有用户明确要求覆盖/升级才传 `-Force`（会先停掉该目录下正在运行的 Prism 进程；用户的账号/环境数据在 `%APPDATA%\prism-browser` 不在安装目录，不会被清掉）；
- `-SmokeTest` 会启动一次做窗口验证：脚本内部已处理 `Remove-Item Env:\ELECTRON_RUN_AS_NODE`（防 DSH 环境继承导致 Electron 以 Node 模式秒退），测试后保持窗口运行给用户用。
- 提醒用户：Prism 社区版构建**无代码签名（NotSigned）**，属预期；安装包许可为 MITNC-1.0（非商业使用限制），本地环境数量不限；改内核、MCP、自动化 API、计划任务属 Pro 功能。

## 阶段 5：接入指纹浏览器（Prism / Opua 等）

详细步骤与防关联建议见 **[references/clients-and-fingerprint-browser.md](references/clients-and-fingerprint-browser.md)**。要点：

1. 引导用户在指纹浏览器软件 UI 中新建或编辑环境（运行中的环境先关闭）：
   - 代理来源：`本地网络或手动配置`（或建好后存入「代理库」以后复用）
   - 代理方式：**`HTTP`**，主机 **`127.0.0.1`**，端口 **`10809`**，用户名/密码留空。
2. 点「检测连接」确认出口 IP = `<VPS_IP>`、地区为 VPS 所在地，然后点 **「应用代理时区」** 和对应语言（如美国环境语言 `en-US`，西雅图时区 `America/Los_Angeles`、华盛顿 `America/New_York`）。
3. 保存后启动环境，在环境浏览器里打开 `https://api.ipify.org` 或 `https://pixelscan.net` 做网页侧最终确认。
4. **禁止依赖加速器系统代理**：Prism「不使用代理」下的检测连接会绕过 WinINET 直连，测出家庭真实 IP 属预期；必须显式在环境里填代理。
5. **系统 Electron 启动陷阱**：在 DSH 终端里用 `Start-Process` 启动 Electron 软件若秒退退出码 0，是继承了 DSH 进程环境的 `ELECTRON_RUN_AS_NODE=1`；仅在子进程作用域执行 `Remove-Item Env:\ELECTRON_RUN_AS_NODE` 后启动即可（用户双击桌面快捷方式不受此影响）。

## 阶段 6：手机接入 VPS

用手机官方 Xray 内核客户端直连 VPS（详见 **[references/clients-and-fingerprint-browser.md](references/clients-and-fingerprint-browser.md)**）：

1. **生成手机扫码二维码与手动参数表**：
   ```powershell
   python "<SKILL_DIR>\scripts\make_node_qr.py" --link-file "$out\node-link.txt"
   ```
   在桌面生成 `VPS-Reality节点二维码.png` 和 `VPS-Reality节点二维码-参数.txt`（每个字段单独成行，方便微信复制到手机粘贴，避免手敲公钥出错）。
2. **安卓只推荐官方 Xray 内核 `v2rayNG`**（直接用脚本帮用户下好 APK 放桌面，省去用户找错山寨包）：
   ```powershell
   python "<SKILL_DIR>\scripts\fetch_android_client.py"   # 自动直连或走本地 10809 等代理下载官方 APK 到桌面
   ```
   传给手机用**数据线或 QQ**（微信会把 `.apk` 改成 `.apk.1` 导致装不上），或连家里同一 WiFi 用临时局域网下载服务（`serve_apk_lan.py --background`）。
3. **为什么强推官方 v2rayNG**：真实案例里用户装了 NekoBox（sing-box 内核），出现两类致命问题——(a) 扫码后「传输层加密」下拉框变成 `none`，服务端日志报 `REALITY: processed invalid connection ... authentication failed`；(b) 手动改成 `reality` 后内核报 `decode config: outbounds[3].public_key: json: unknown field "public_key"`（sing-box 新版把字段改名 `password` 而 UI 未同步）。换官方 v2rayNG（Xray 内核）扫码一次即通。
4. **iPhone**：需美区/港区 Apple ID，在 App Store 下免费的 **Streisand**（或付费 **Shadowrocket**），扫码导入。
5. **手机分流与流量**：提醒用户手机路由选「绕过局域网及中国大陆地址」（规则模式，非全局），微信/淘宝直连国内不走美国；手机直连 VPS 与电脑互不依赖，共用 VPS 每月套餐流量（如 1TB），不要拿 IP 批量注册或跑 BT/PT。

## 排障速查（先看症状定位，更多细节与调试命令见参考文档）

| 症状 / 报错原文 | 根因 | 处理 |
| --- | --- | --- |
| VPS 海外探测 22 通、家里直连 22/80/443 全 timeout，但 `223.5.5.5:443` 通 | 分到 GFW 黑洞二手 IP | 销毁空实例换 IP（换机房池）重测 `check_ip_reachability.py` |
| Prism 检测显示家庭真实联通 IP，但加速器已选美国 | Prism 环境选了「不使用代理」绕过 WinINET；或填了失效加速器本地端口 | 环境里显式填 `HTTP 127.0.0.1 10809` |
| 手机报 `Connection reset by peer`，服务端日志 `REALITY: processed invalid connection from <ip>: ... authentication failed or validation criteria not met` | 流量到了 VPS 但 Reality 校验没过；本实战主因是客户端「传输层加密」下拉框是 `none` 未选 `reality` | 若 Xray 内核客户端改下拉到 `reality`；若是下面那种 `unknown field` 直接换官方客户端 |
| 手机报 `decode config: outbounds[3].public_key: json: unknown field "public_key"` | NekoBox 等 sing-box 客户端 UI 写旧字段名，新版 sing-box 要 `password` | 无法改参数修复，直接换官方 `v2rayNG` |
| 隧道 curl 测速出现 `403 Forbidden nginx`（如 `api.ip.sb`） | IP 查询站拦截 curl 默认 UA，不是隧道断 | 换带 Chrome UA 的 `curl.exe -A "<UA>"` 测 `api.ipify.org` / `ipinfo.io` |
| 用户双击/脚本启动 Electron 应用后秒退、ExitCode=0、无窗口 | 继承了 `ELECTRON_RUN_AS_NODE=1` 变成纯 Node 运行 | 启动子进程前 `Remove-Item Env:\ELECTRON_RUN_AS_NODE` |

服务端临时开握手诊断（仅在需要区分 SNI/ShortId/PublicKey 时用，完事必须恢复生产）：
- SNI 不匹配时服务端日志为 `server name mismatch: ...`；而 `authentication failed or validation criteria not met` 只会是 **ShortId 不匹配或 PublicKey/AEAD 解密失败**（详见参考文档源码判据）。
- 临时加 `shortIds: ["<原sid>", ""]` + `show: true` + `loglevel: "info"` 重启，若手机立刻通即证明客户端没传 sid；若仍失败且日志无 `ClientShortId` 打印则是公钥不对。**排完立即恢复严格生产配置。**

## 收尾清单（交付用户前逐项确认）

- [ ] VPS 保持 `Running`，`systemctl is-active xray` 为 `active`，UFW 已放行 443 与 SSH，BBR 开启。
- [ ] 服务端 `loglevel` 为 `warning`、`show` 为 `false`、`shortIds` 仅含正式 shortId。
- [ ] `verify_tunnel.ps1` 全部 PASS（Prism 口国内外都走 VPS；日常口国内外分流正确）。
- [ ] Windows 全局系统代理状态符合预期（平时关闭或只指向日常口 `10811`，不指向 Prism 口）。
- [ ] 用户听得懂日常怎么开关：桌面「开启/关闭日常外网」只管日常上网，Prism 环境独立走 VPS，手机直连 VPS 独立使用。
- [ ] 提醒费用与销毁规则：$5/月按小时扣费，Vultr 点 `Stop` 不停止计费、点 `Destroy` 才停止且清空数据；不要用这台 IP 批量注册新 Meta/金融账号或跑 BT/PT。
