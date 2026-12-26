# 指纹浏览器接入、手机客户端选择与排障手册

## 一、指纹浏览器（Prism Browser Community / Opua）接入要点

### 1. 环境代理怎么填
- 环境运行中先关闭窗口，再点「编辑浏览器环境」（或去「代理库」编辑已绑定的条目，会自动同步到绑定它的环境）。
- 参数：
  - 代理来源：`本地网络或手动配置`
  - 代理方式：`HTTP`
  - 主机：`127.0.0.1`，端口：**`10809`**（本技能 Prism 专用全代理口）
  - 用户名 / 密码：留空
- 点「检测连接」→ 出口 IP 应为 VPS 固定 IP → 点 **「应用代理时区」**（按 VPS 所在城市自动匹配，西雅图是 `America/Los_Angeles`、华盛顿是 `America/New_York`，不要手写纽约给西雅图）→ 语言选 `en-US` → 保存创建。
- 保存时勾「保存并绑定到代理库」，以后新建环境直接从「代理库选择」复用。
- 启动环境后在环境浏览器内打开 `https://api.ipify.org` 或 `https://pixelscan.net` 二次确认网页侧 IP、时区一致。

### 2. 为什么必须在本机给 Prism 单独一个「全代理口」
普通翻墙客户端默认路由是「国内网站直连、国外走代理」，适合日常电脑上网；但放进指纹浏览器会带来两个风险：
1. 环境内访问带国内域名/IP 的第三方资源或测 IP 站时直连，**暴露了真实家庭 IP**，和国外代理出口 IP 同时出现在同一账号行为里；
2. 国内网站看到来自家庭 IP 的请求，可能给同一设备/浏览器画像混入国内地区标签。

因此在 `E:\dsh\rea\proxy` 的工作区里用 Xray `routing.rules` 的 **`inboundTag`** 字段把入站拆开（两个入站组共用同一个 `proxy` 出站和同一个 `xray.exe` 进程）：
- Prism 入站（`10808`/`10809`）：无 `geosite:cn` 直连规则，仅 `geoip:private` 阻断，其余全部落入默认第一个出站（`activate.ps1` 保证 `outbounds[0].tag = 'proxy'`）。
- 日常入站（`10810`/`10811`）：带 `inboundTag` 限定规则把 `geosite:cn`/`geoip:cn` 和 `geosite:private`/`geoip:private` 导到 `direct` 出站，其余海外流量走默认 `proxy` 出站。
- 日常系统代理开关（`daily-proxy-on.ps1`）只把 Windows WinINet 指向 `127.0.0.1:10811`，因此**开日常外网也不改变 Prism 环境的出口 IP**（Prism 显式代理优先级最高）。

### 3. Prism 已知实用知识（实测确认）
- Prism Browser Community（`DFarm6/Prism-Browser-Community`）：它是 **Electron** 桌面壳 + 内置 Chromium 144 定制内核（`resources\kernels\current\chrome.exe`）。
- **自动化安装**：直接用本技能的 `scripts\install_prism.ps1`（`-InstallDir` 指定目录，`-SmokeTest` 启动验证）。选官方 Releases 的 **Windows `portable.zip`** 而不是 MSI 的原因：MSI 常忽略自定义安装目录写死默认路径，而 portable.zip 就是完整的解压目录，直接解压即可精准落到用户要求的任意路径；解压时顺便完成 SHA-256 比对。若用户要求装 MSI，也可下载后静默参数安装并核对注册表路径，但默认 zip 最干净可控。
- 免费版：本地环境数量不限，内置 Chromium 144 内核免费可用；**改/换/下载其他浏览器内核**（会提示「修改浏览器内核需要 Prism Pro」）、**MCP**、**自动化 API（automation-api）**、**计划任务（scheduler）** 属于 Pro 激活功能，手动多开用不到可忽略激活弹窗。
- 环境数据目录：默认在 `C:\Users\<用户>\AppData\Roaming\prism-browser\vault\`（`profiles.json` 存环境元数据）。
- 如果用了非官方面板（如 Tauri 壳的 Opua，安装时内嵌 MV3 扩展 `inject.js` 改指纹）：这类 JS 注入方案在 Web Worker、字体、屏幕分辨率等维度覆盖较弱；Prism 自带定制 C++ 内核覆盖更全。

---

## 二、手机客户端选型与真实踩坑（重要）

### 1. 各平台推荐结论（给用户时直接定死，别给一堆选项）

| 手机系统 | 唯一首选客户端 | 下载与安装要点 |
| --- | --- | --- |
| **安卓 Android** | **`v2rayNG` 官方版**（Xray 内核，GitHub 仓库 `2dust/v2rayNG`） | 用 `scripts/fetch_android_client.py` 在电脑上下好 APK 再传给手机；或用 `serve_apk_lan.py` 局域网下载。认准官方界面：顶部「配置项」、下方有 `Default` 分组标签、底部状态文字。 |
| **iPhone** | **Streisand**（免费，支持 Reality） | 必须用美区/港区 Apple ID 登录 App Store 才能搜到（国区商店搜不到）；也可选付费买断的 **Shadowrocket（小火箭）**。 |
| **华为纯血鸿蒙 NEXT** | 安卓 apk 不能装 | 需要单独问用户系统版本再配鸿蒙原生客户端。 |

### 2. 传 APK 到安卓手机的坑
- **微信文件传输助手传 `.apk` 会自动改名成 `.apk.1`**，点击无法安装（要么去文件管理把 `.1` 后缀删掉，要么改用数据线或 QQ 文件传输）。
- 局域网 WiFi 下载法：`serve_apk_lan.py --background` 在电脑上临时起 HTTP 服务，生成 URL `http://<电脑局域网IP>:8765/v2rayng.apk` 的二维码让手机连家里同一 WiFi 下载（必须手机先关 5G/连 WiFi）。注意 **Windows Public 网络配置文件下防火墙可能拦截非本机访问（当前进程非管理员无法直接加防火墙规则）**，手机打不开时立即退回数据线/QQ 拷贝，不要死磕。
- 安装完认准 **v2rayNG（蓝白 V 图标）**，先停掉旧软件 VPN 再开新软件（手机同一时间只能生效一个 VPN 隧道）。

### 3. 两类真实客户端故障及证据链（排障必读）

#### 故障 A：手机显示 `Connection reset by peer` / `无互联网连接`
- 服务端开启临时调试后日志大量出现：
  `transport/internet/raw: REALITY: processed invalid connection from <手机IP>:<端口>: authentication failed or validation criteria not met`
- 含义：**手机的 TCP 包已经到达 VPS 的 443 端口**，但 Reality 握手认证未通过，被服务端当普通无效流量退回伪装目标（`dest`）网站，客户端拿到目标网站真实证书后报错重置。
- 本实战根因：用户手机上装的客户端（界面标题「配置」、`编辑 VLESS 配置` 的 NekoBox）扫码导入链接后，编辑页里 **「启用 TLS」开关开着，但「传输层加密」下拉框值是 `none`**（应该是 `reality`），导致根本没发 Reality 握手。

#### 故障 B：手动把「传输层加密」改为 `reality` 后弹红字
- 报错：`启动失败 — config validation failed: decode config: outbounds[3].public_key: json: unknown field "public_key" [build 1.0.2+14]`
- 根因：这是 **sing-box 内核**的配置解码报错（Xray 内核永远不会报这种 JSON 字段格式错误）。NekoBox 等 UI 里「公钥」字段仍往 JSON 写旧键 `public_key`，而它打包的新版 sing-box 内核已经废弃 `public_key`、改认 `password` 字段。
- 结论：**这不是 VPS 配置问题，改任何 UUID/公钥/SNI 都没用**，只能换 Xray 内核的客户端（官方 `v2rayNG`）或在自定义 JSON 配置里改写为 `password`（新手不建议手搓 JSON，直接换官方客户端最稳）。换官方 v2rayNG 后扫码结果界面显示 `VLESS / reality` 和「连接成功：延时 xx ms」即成功。

### 3. 如何科学区分 SNI / ShortId / 公钥（服务端源码级判据）
来自 Xray Reality 底层库（`github.com/xtls/reality`，`tls.go`）的校验顺序：
1. 先检查 `serverNames`：`if !config.ServerNames[hs.clientHello.serverName]` → 报错 `server name mismatch: ...`。若日志出现 `server name mismatch` 就是客户端 SNI 写错或没填。
2. 再检查 SessionId 解密（用公钥 ECDH 推导的 AuthKey 做 AEAD 解密）及 `ShortIds` 表：失败时统一报 **`authentication failed or validation criteria not met`**，对应两种可能：**ShortId 不匹配（或客户端没传 sid 为空）** 或 **PublicKey 不对导致解密失败**。
3. 版本与时间窗：`MinClientVer`/`MaxClientVer`/`MaxTimeDiff` 默认未设（0 / nil）时不限制。

**二分定位实验**（需经用户手机配合重连一次）：
- 服务端临时在 `realitySettings` 设置 `"shortIds": ["<正式sid>", ""]`（允许空短 ID）并设 `"show": true`，`log` 设 `"loglevel": "info"`，重启 xray：
  - 若手机立刻连通 → 证明就是客户端没带短 ID（参数解析问题）；
  - 若仍失败且日志里没有来自手机 IP 的 `hs.c.ClientShortId` 打印 → 说明 AEAD 解密就没过，即**公钥（PublicKey）不一致或填错**（例如手敲漏了末尾字符，公钥框宽只显示前 33 位容易漏看末尾 `wMh9j6v38`）；
  - 若打印出了 `ClientShortId` 但仍失败 → 看后续 VLESS 报错（UUID 或 flow 问题）。
- **用完必须恢复生产**：改回 `"loglevel": "warning"`、`"show": false`、`"shortIds": ["<正式sid>"]`（去掉空串），重启 xray 并清理临时源码/日志文件。

## 三、手机日常使用建议（传达给用户）
- **分流**：手机客户端路由选「绕过局域网及中国大陆地址」（规则模式），不要选「全局（Global）」，否则微信、淘宝、支付宝全绕美国既卡又容易异地风控。
- **独立性与流量**：手机直连 VPS，电脑关机照用；手机与电脑 Prism 共享 VPS 每月套餐流量（常见 1TB/月）。
- **IP 纯净度科普**：正常用手机浏览中国网站不会降低 VPS IP 纯净度（纯净度由 IP 的 ASN 类型、历史黑名单、独享程度决定）；真正影响账号安全的是**同一个账号固定 IP 环境登录、不要频繁换国家 IP 来回登**，以及**不要用 VPS 机房 IP 批量注册新账号或跑 BT/PT（防 DMCA 投诉）**。

## 四、常见延伸：Meta / Muse 账号注册安全锁（实战背景知识）
- 用 Vultr 等**机房 IP + 新邮箱 + 新浏览器环境**裸注册 Meta/Muse 新号，非常容易触发 `Confirm it's you with a card`（要求绑国际信用卡/借记卡做小额预授权身份验证）。页面右上角只有 `Log out` 和 `Download your information` 没有 `Try another way` 时属于**硬性绑卡死锁**，救号性价比极低（刚建的空号直接放弃）。
- 解决办法：
  1. 已有老 Facebook / Instagram 号 → Muse 登录页直接授权老号（老号自带信誉，通常免卡锁）；
  2. 新号去**手机官方 Muse App + 真实手机号**注册（手机号输入框填国际格式 `+86<11位手机号>`，不要只填 11 位让美区环境误按美国号码校验）；联通号收 Meta 境外短信可能延迟或进「骚扰拦截」箱，别连续猛点重发；
  3. 虚拟预付卡（Wildcard 等）用来过 Meta 实名绑卡核验拒卡率高且有开卡费，不推荐；找代绑卡风险更大（他人卡关联封号）。
- 成功注册后 Muse 可用中文对话（模型支持中文自动回复中文），界面语言保持英文 US 即可，注册初期固定 IP 养号几天别来回换环境。
