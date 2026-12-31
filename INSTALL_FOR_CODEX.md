# 给 Codex 的安装入口

收到「帮我安装这个项目」时，使用正式发行包。**不要先克隆子模块、搭建编译环境、重跑整个测试套件或另写安装脚本。** 用户明确要开发或审查源码时才走 [构建流程](docs/build.md)。

## 执行

1. 确认系统和架构，检查已有 Codex 用户目录、自定义 CODEX_HOME 和同名 MCP。只查是否存在，不要打印配置全文。安装器负责备份、冲突检查及合并。保留用户模型、API 和其他 MCP。
2. 已有仓库时直接从根目录执行对应入口。它会下载匹配架构的已发布文件、核对 SHA-256 再启动安装器，不要求子模块。

   macOS
   ```sh
   ./install.sh
   ```

   Windows x64
   ```powershell
   .\install.ps1
   ```

   只有链接时，优先从 [Releases](https://github.com/Chance-is-me/codex-gemini-bridge/releases/latest) 下载压缩包与同版本 SHA256SUMS.txt，核对相应文件再解压。Apple Silicon 选 macos-apple-silicon，Intel Mac 选 macos-intel，Windows 选 windows-x64。Mac 打开 Codex Gemini Bridge.app，Windows 运行 Setup.exe。不要关闭系统安全策略或清除下载隔离属性。
3. 首次使用时说明这是非官方网页接入，建议专用 Chrome 个人资料。让设备主人确认系统安装、Chrome 加载扩展及账号勾选。安装器会打开本机网页。不要替用户选择账号、启用自动切换、开启登录启动或复制凭证。无需手填邮箱、序号、服务器地址、会话或管理口令。
4. 在网页确认 Codex MCP 握手、扩展同步时间、已选账号的身份及 5 小时和每周用量。必要时重开 Codex，使用 `codex mcp get gemini_web` 检查注册。用户明确邀请 Gemini 参与后，再用无敏感数据的最小问题做真实验证。不要为了测试而自行提交私人项目。

## 升级与恢复

从 1.x 手动运行的网关先在原终端停止。安装器管理的旧版登录启动项会自动迁移。旧配置不要求重新输入邮箱；升级后在 Chrome 扩展管理页重新加载同目录扩展，核对新增权限。不要加载源码中的 extension 目录。

本机页面默认使用 127.0.0.1:18083，冲突会改用本机其他端口，请以打开的页面为准。只有只读权限时重开安装器。可先点「诊断与修复」，必要时使用 `./install.sh --repair` 或 `.\install.ps1 -Repair`。手动配置过的同名工具冲突时保留原文件，先说明具体冲突。

完整卸载必须获得用户明确指示。使用 `./install.sh --uninstall` 或 `.\install.ps1 -Uninstall` 并确认，随后在 Chrome 移除配套扩展。不要使用宽泛的目录清理命令。
