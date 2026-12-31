# 源码安装、验证和卸载

普通用户优先下载发行包，见 [Mac 入门](macos.md) 或 [Windows 入门](windows.md)。这页是手动源码安装说明。

## 构建

按 [首页](../README.md) 的顺序克隆、编译、测试。漏掉子模块时可在项目根目录补跑 `git submodule update --init --recursive`。仓库使用原版源码加配套补丁，不能拿未打补丁的上游发行版替换。

```sh
python3 -I -B scripts/manage.py install
python3 -I -B scripts/manage.py init
```

安装器把程序放进 `~/.local/share/codex-gemini-bridge/bin`。数据、密钥和配置都放在它的父目录中。初始化时在本机终端填默认个人邮箱，第二个邮箱可以直接回车跳过。双账号要求同一浏览器会话内有两个获准使用的个人账号，备用账号的序号对应其 Gemini 地址中的 `/u/N/`。邮箱只用来在本地生成核验摘要。摘要也属于隐私数据。

## 配置个人会话

1. 运行 `python3 -I -B scripts/manage.py start`，保留终端。查看 [本机用量](http://127.0.0.1:18083/status)。
2. 首选 [Chrome 扩展接入](extension.md)。安装器已经在用户私有目录中准备了本机扩展。加载完成后，需要本人点击确认启用。
3. 另开终端，在仓库根目录运行 `python3 -I -B bridge/control.py accounts`。检查 `verified` 和两个用量窗口。模型是否能实际返回 High 需通过一次真实调用核验。

若不能使用扩展，可在受口令保护的[本机管理页](http://127.0.0.1:18083/admin/)按上游说明配置已授权会话。只启用一条默认会话。管理口令位于用户私有目录下的 `admin-token`，不要发给模型。

## 添加到 Codex

执行 `python3 -I -B scripts/manage.py codex`。这条命令只打印配置。把输出合并到用户的 Codex 配置文件（通常是 `~/.codex/config.toml`）。已有 `gemini_web` 配置时先检查差异，不能重复声明。不要覆盖现有模型设置。

选择一个项目，把 [模板](../templates/AGENTS.md) 加到 AGENTS.md，或在希望全局使用时合并到用户级规则。用 `codex mcp get gemini_web` 核对命令和路径。新开会话，先说“请查询 Gemini 的本机连接状态”，再用公开问题验证回答。旧会话可能需要重新打开。

## 单账号和双账号

| 模式 | 顺序 |
| --- | --- |
| `primary` | 固定主账号。单账号安装仅支持这一项 |
| `secondary` | 固定备用账号 |
| `auto` | 主账号优先 |
| `auto_secondary` | 备用账号优先 |

从命令行切换示例为 `python3 -I -B bridge/control.py select primary`。设置对下一次调用生效。两个账号共用同一浏览器登录会话，但每次发送前会分别核验当前身份。工具不尝试自动发现或使用其他账号。

## 网页查看状态和可选自启

在浏览器打开 [用量与账号](http://127.0.0.1:18083/status)。首屏先显示上次数据，页面可见时按需刷新，失败时标明旧数据。首次连接时展开「如何用 Chrome 扩展连接？」查看步骤。网页只展示通用账号名称，不展示个人邮箱。双账号模式的切换和 MCP 共用同一份偏好设置。

从源码升级时，先停止旧网关并退出 Codex，更新代码后执行 `git submodule update --init --recursive`、`sh scripts/build-gateway.sh` 和 `python3 -I -B scripts/manage.py install`。不用重新初始化。按原方式启动网关，打开用量页。

需要登录自启时，先停止手动启动的网关，再执行 `python3 -I -B scripts/manage.py enable`。若已启用，执行 `python3 -I -B scripts/manage.py disable` 停止并移除该启动项。Linux 可手动运行 start 或使用自己的服务管理器。

## 常见问题

- **未配置**。检查 18083 端口、服务是否在运行、是否使用配套的网关，以及是否只有一条启用的默认会话。
- **身份未知**。核对登录顺序和邮箱。不要把账号摘要或 Cookie 贴到问题单中。若需要重配，在停止服务后将旧状态目录移到私有位置，再安装、初始化和绑定。旧目录仍包含敏感数据。
- **没有 High 或额度信息**。网页可能改名、改协议或未向该账号开放。先在网页版确认。不要关闭校验来消除错误。
- **需要升级**。先停用服务，检视更新，再更新子模块并重新构建、安装。重启后重新验证。安装本身不改写旧的登录数据。

## 移除

停止服务并移除可选的同步扩展。仅移除本项目的 MCP 配置段和协作规则，保留用户的其他设置。确认无须保留会话、配置或本地备份后，通过文件管理器删除本项目的私有状态目录。按需在 Google 账户的设备管理中结束对应会话。
