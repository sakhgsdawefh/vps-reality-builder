# vps-reality-builder

VPS 买完 IP 就被墙？试试 vps-reality-builder——从真实踩坑沉淀的 Muse / Agent Skill：买 VPS 选套餐与支付避坑 → IP 被墙（GFW 黑洞）检测与换 IP → SSH 一键部署 VLESS + Reality + XTLS-Vision 节点 → Windows 本地双通道分流（指纹浏览器全代理 vs 日常国内外分流一键开关）→ Prism / Opua 接入 → 安卓 / iPhone 手机扫码接入 → 排错手册。

## 怎么安装

把本仓库整个下载或克隆下来，文件夹改名为 `vps-reality-builder`（里面必须直接能看到 `SKILL.md`），复制到用户级技能目录，不要多套一层文件夹：

- Windows：`%USERPROFILE%\.agents\skills\vps-reality-builder\`
- 若你的客户端有专属技能目录（例如 `~/.claude/skills`、`~/.codex/skills`），放进对应目录同样可用。

重新打开一个 Agent 会话（或让宿主刷新技能目录），在可用技能列表里看到 `vps-reality-builder` 即安装成功。

## 使用前提与依赖

- 运行环境：Windows 10/11 + Python 3.8 及以上（`python` 在 PATH 中）。脚本会自动通过 pip 安装 `paramiko` 和 `segno`（已内置清华镜像加速，需联网）。
- 服务端部署阶段不依赖本地工作区；阶段 4 的本地客户端脚本 `setup_local_client.ps1` 针对便携 Xray 管理工作区布局（包含 `scripts\add-node.ps1`、`activate.ps1`、`start.ps1`、`stop.ps1` 以及 `config\config.template.json`）。没有这套工作区时，运行时用 `-ProxyRoot "你的路径"` 传入，或手动用任何 Xray 客户端导入部署后生成的 `node-link.txt`（vless:// 链接）。
- 只读盘点与 `check_ip_reachability.py`（IP 直连 / 被墙检测）是纯标准库只读工具，拿到任何 VPS IP 都能独立使用。

## 触发方式示例

- 「帮我用 vps-reality-builder 在 Vultr 搭一个 Reality 节点」
- 「新买的 VPS IP 帮我测一下是不是被墙了」
- 「把指纹浏览器和日常上网的代理分开配置」
- 「帮我手机扫码连 VPS」

## 安全提示

- 本仓库不包含任何部署者个人的 VPS IP、账号、密钥或本机实例档案。
- 请妥善保管你自己部署生成的 `node-info.json`（含节点 UUID）和 SSH 密码文件；`vless://` 链接等同于你节点的使用凭据，不要公开发到网上。
- 不要对存有数据的生产服务器执行 `Destroy`（销毁）操作。
- 请在遵守你所在地区法律法规的前提下使用本技能。

## License

MIT
