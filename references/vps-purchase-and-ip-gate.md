# 云服务器购买、支付与 IP 直连闸门实战指南（以 Vultr 为例）

## 1. 充值前准备与账户安全

- Vultr 账户初始余额常为 `$0.00`、信用额度 `$0.00`，未充值前无法部署。
- 入口：`Billing`（账单）→ 付款方式列表 `Credit Card / Paypal / Crypto / Alipay / Wire Transfer` → 选 **Alipay**。
- 首次最低充值通常 **$10**，支持支付宝扫码按人民币实时汇率结算；充 $10 不是押金，直接变账户余额，按小时消耗。

### 支付宝账单表单常见卡点（全部实战踩过）
1. **页面机翻**：浏览器自动翻译会把 `Billing City` 翻成 **「比灵城」**（只需改成城市拼音如 `Tianjin`）、把菜单「Orchestration」（容器编排）翻成 **「管弦乐」**（与部署 VPS 无关，不要点）。
   - 建议**关掉浏览器自动翻译，保持英文原页**操作：自动翻译会改动 React 按钮的文本节点，常导致表单按钮状态卡死。
2. **Your Name 校验**：如果名字变成带单引号的怪串（如 `t't`），改成正常拼音（如 `tao tao`），**名字里不要带单引号 `'`**。
3. **地址与城市**：`Billing Address` 填住址拼音（如 `Nankai District, yingshuidao Road`），`Billing City` 填城市拼音（如 `tianjin`），`Country/Region` 保持 `China`，`Billing Postal Code` 填 6 位邮编（如天津通用 `300000`）。
4. **「Pay with Alipay」按钮一直灰**（输入框都填满、勾选框也打了勾）：
   - 默认 `$10` 蓝框只是样式，React 状态未写入 → **先点 `$25` 再点回 `$10`**；
   - `I Agree to the Terms of Service` **取消勾选再重新勾上**；
   - 点开 `Country/Region` 下拉重新选一次 `China`；各文本框点进去末尾加空格再删掉（触发 input 事件），最后点页面空白处 blur；
   - 仍不行按 `Ctrl+F5` 强制刷新（关掉自动翻译）重填。
5. **防支付风控**：账单国家是 `China` 但浏览器挂着美国代理出口 IP，容易触发 Vultr 反欺诈审核或订单取消。**付支付宝时断开加速器用国内直连 IP 最顺**（支付宝国内直连完全正常）。
6. 付款成功后回 Dashboard 确认 `Account Balance` 变成 `$10.00`（有时浏览器自动填邮箱名导致误跳，用户重试成功即可）。

## 2. 部署 VPS 网页选项核对（新版分步向导 / 单页）

入口：左侧 **`Compute`**（计算）→ Instances，或左下蓝色 **`Quick Deploy`**（Ctrl+Shift+E）。不要点 `Orchestration`。

| 项目 | 正确选择 | 常见陷阱 |
| --- | --- | --- |
| 类型 | `Cloud Compute - Shared CPU` | 不要选 `Optimized`（高性能 CPU 贵）、`High Frequency`、`Bare Metal` |
| 套餐型号 | **`vc2-1c-1gb`**（1 vCPU / 1 GB RAM / 25 GB SSD / 1 TB 流量，`$5.00/mo`、`$0.007/hr`） | **`vc2-1c-0.5gb-v6`（$2.50）末尾 `-v6` 是纯 IPv6 版，不带公网 IPv4！国内直连 IPv6 常不通，千万别选** |
| 机房位置 | 首选美西 `Los Angeles` 或 `Seattle`（西雅图） | 洛杉矶 `45.32.x.x` 段二手被封 IP 多；分到被墙 IP 换 Seattle / Silicon Valley |
| 系统 Image Version | **`Ubuntu 22.04 LTS x64`**（或 `24.04 LTS`） | 向导常默认最新非 LTS 尝鲜版（如 `Ubuntu 26.10 x64`），生命周期短且脚本兼容差；Image 下方多余 `Select...` 可选项留空即可 |
| Auto Backups | **关闭 / 不勾选** | 默认勾选会在 Summary 产生 `Features Cost $1.00`，总价变 `$6.00/mo`；关掉后确认 `Total Cost = $5.00/mo` |
| IPv4 | `Connectivity: Public (IPv4)` | 不要选 IPv6 Only |
| SSH Keys / 防火墙组 | 首次先留空（默认 root 密码登录，方便远程配置） | 如果手动给实例绑了 Vultr 外部 Firewall Group，记得确认组里放行了 TCP 443 |

### 新版分步向导按钮说明
- 位置选择页右下角按钮写的是 **`Configure →`（配置 →）**，那是「下一步」不是部署！图像（Image）显示 `...` 说明系统还没选。
- 一路到 Summary 显示 `Instance Cost $5.00`、`Features Cost $0.00`（或没有该行）、`Total Cost $5.00/mo` 后再点最后的蓝色 **`Deploy →`**。
- 部署后 1–2 分钟状态变绿色 **`Running`**，在实例详情页点眼睛图标复制 **IP Address** 和 **Password**（提醒用户尽量用复制图标复制密码粘贴，避免手动抄写 `!i`/`l`、`0`/`O` 混淆）。

## 3. IP 直连闸门：怎么判断 IP 被墙（GFW 黑洞）而不是其他故障

### 典型现象对照
- **被 GFW 黑洞的二手 IP**（实战案例：洛杉矶 某洛杉矶被墙 IP（形如 `45.32.x.x`））：
  - 海外节点（东京、越南、伊朗、阿塞拜疆等，`check-host.net` 外部 TCP 检查）连 `22` 端口 **0.11 秒全部成功**；
  - 国内家庭宽带直连该 VPS 的 `22`、`80`、`443` 端口 **全部超时（timeout / dropped packets）**，ping 也不通；
  - 而同一家庭宽带直连国内 `223.5.5.5:443` 和海外 GitHub（解析出的 `api.github.com` IP `:443`）**都能秒连**。
  - 结论：IP 本身在国内被运营商/GFW 直接丢包黑洞，**Reality 也救不了 IP 黑洞**，必须换 IP。
- **对照 IP 选择注意**：不要用 `1.1.1.1:443` 或 GitHub 固定 `140.82.x.x` 当对照——这些 IP 在国内本身常被封导致超时，会造成误判。用 `223.5.5.5:443`（国内阿里 DNS）和 DNS 实时解析的 `api.github.com:443`。
- **`Connection refused` vs `timeout` 区别**：`refused`（RST 拒绝）说明主机网络可达、只是该端口没进程监听（部署 Xray 前 443 未监听可能 refused 或经中间链路透传，正常）；`timeout` 是包被丢弃，全端口 timeout 且海外通才是 IP 黑洞特征。

### 更换干净 IP 最省钱做法
- 刚建几分钟的空 VPS（里面啥都没装）：在实例列表右侧 `⋮` → **`Destroy`** 销毁（只扣几分钱按小时费用），**销毁后重新 Deploy** 即可免费获得新公网 IP。
- 连续踩雷建议换机房池：LA 被墙 → 换 **`Seattle`**（本次实战一次抽中干净 IP <西雅图干净 IP>）或 **`Silicon Valley`**。不要在同一个污染段反复重开十几次。
- 外部 TCP 检查 API（无需登录）：
  - 请求 `https://check-host.net/check-tcp?host=<IP>:22&max_nodes=4`（Header `Accept: application/json`）拿 `request_id` 和 `nodes`；
  - 等约 6 秒后拉 `https://check-host.net/check-result/<request_id>`，返回各节点耗时即表示能连上（`check-host.net` 结果页在国内偶尔慢，用本地代理请求或重试）。

## 4. Windows 本机网络环境要点（DSH 环境）

1. **curl 与系统代理分离**：Windows `HKCU:\...\Internet Settings` 里 `ProxyEnable=1` 不会影响 `curl.exe` 或 Go 程序 `xray.exe` 的直连出站——它们需要显式参数（curl 加 `--proxy http://...`）。
2. **加速器本地端口监听会变**：商业加速器（如 `hongmoCore`）切模式/断开连接时本地混合代理端口（如 `7892`）可能停止监听，但进程仍在；用 `Get-NetTCPConnection -State Listen -OwningProcess <pid>` 查它当前真正监听的端口，别盲目假设 7892 一直可用。
3. **DSH 自带 `ELECTRON_RUN_AS_NODE=1`**：在 DSH PowerShell 子进程里直接 `Start-Process` Electron 应用（如 Prism、Chrome 包壳工具）会继承该环境变量，导致以纯 Node 模式秒退（ExitCode 0、无窗口、无报错日志）。正确做法是在当前启动命令的作用域先 `Remove-Item Env:\ELECTRON_RUN_AS_NODE` 再 `Start-Process`；这只影响当次子进程环境，不影响 DSH 宿主。
4. **pip 装依赖慢**：用清华镜像 `-i https://pypi.tuna.tsinghua.edu.cn/simple --disable-pip-version-check`（脚本已内置自动安装 `paramiko`、`segno` 逻辑）。
