# vps-reality-builder（VPS 自建代理 + Prism 指纹浏览器全流程 Agent Skill）

基于真实实战封装的 Vultr VPS + VLESS Reality + XTLS-Vision 部署与排障技能，覆盖：
买 VPS 选套餐/支付宝支付避坑 → IP 被墙（GFW 黑洞）检测与免费换 IP → SSH 一键装 Reality 节点 →
Windows 本地双通道分流（指纹浏览器全代理 vs 日常国内外分流一键开关）→ **一键下载校验安装 Prism Browser 指纹浏览器** → Prism/Opua 环境接入 → 安卓/iPhone 手机扫码接入 → 排错手册。

## 怎么安装

1. 解压本压缩包，得到完整的 `vps-reality-builder` 文件夹（里面必须直接能看到 `SKILL.md`）。
2. 把整个 `vps-reality-builder` 文件夹复制到用户级技能目录（不要多套一层文件夹）：
   - Windows：`%USERPROFILE%\.agents\skills\vps-reality-builder\`（即 `C:\Users\<你的用户名>\.agents\skills\vps-reality-builder\`）
3. 重新打开一个 Agent 会话（或让宿主刷新技能目录），在可用技能列表里看到 `vps-reality-builder` 即安装成功。
   - 若你的客户端有专属技能目录（例如某些工具读 `~/.claude/skills` 或 `~/.codex/skills`），放进对应目录同样可用。

## 使用前提与依赖
- 运行环境：Windows 10/11 + Python 3.8 及以上（`python` 在 PATH 中）。脚本会自动通过 pip 安装 `paramiko` 和 `segno`（已内置清华镜像加速，需联网）。
- **安装 Prism 浏览器脚本（`scripts\install_prism.ps1`）完全独立可用**：支持 `-InstallDir` 指定安装目录、自动寻找 GitHub 可用线路、强制 SHA-256 校验、建桌面快捷方式，以及 `-SmokeTest` 启动验证。直接运行命令示例：
  `powershell -NoProfile -ExecutionPolicy Bypass -File ".\install_prism.ps1" -InstallDir "E:\Apps\Prism Browser Community" -SmokeTest`
- **关于本地 Xray 工作区（重要）**：阶段 4 的本地客户端脚本 `setup_local_client.ps1` 默认针对形如 `E:\dsh\rea\proxy` 的便携 Xray 管理工作区（包含 `scripts\add-node.ps1`、`activate.ps1`、`start.ps1`、`stop.ps1` 以及 `config\config.template.json`）。如果你的电脑没有这套工作区：
  - 先把整套便携 Xray 工作区复制到你指定的路径，运行时用 `-ProxyRoot "你的路径"` 参数传给 `setup_local_client.ps1`；或者
  - 手动用任何 Xray 客户端导入部署后生成的 `node-link.txt`（vless:// 链接）使用节点（服务端部署阶段和 Prism 安装阶段都不依赖该工作区）。
- `check_ip_reachability.py`（IP 直连/被墙检测）是纯标准库只读工具，拿到任何 VPS IP 都能独立使用。

## 安全提示
- 本分享包为通用干净版，不包含任何部署者个人的 VPS IP、账号、密钥或本机实例档案。
- 请妥善保管你自己部署生成的 `node-info.json`（含节点 UUID）和 SSH 密码文件；`vless://` 链接等同于你节点的使用凭据，不要公开发到网上让别人蹭流量。
- 不要对存有数据的生产服务器执行 `Destroy`（销毁）操作；法律合规风险自行了解并承担。

## 触发方式示例
- 「帮我用 vps-reality-builder 在 Vultr 搭一个 Reality 节点」
- 「帮我下载安装 Prism 指纹浏览器到指定目录」
- 「新买的 VPS IP 帮我测一下是不是被墙了」
- 「把指纹浏览器和日常上网的代理分开配置」
- 「帮我手机扫码连 VPS」