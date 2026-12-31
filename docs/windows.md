# Windows x64 安装与更新

[下载 Windows x64 ZIP](https://github.com/Chance-is-me/codex-gemini-bridge/releases/latest/download/codex-gemini-bridge-windows-x64.zip)

1. Windows 10 / 11 x64，先安装 Codex 和 Chrome。在 ZIP 上选择「全部解压」，再双击文件夹里的 Setup.exe。不要单独拖出 EXE。内含运行环境，不需要 PowerShell 或终端。程序未做商业签名，请先核对下载来源与校验值，不要关闭安全软件。
2. 在安装网页复制扩展目录。到 Chrome 的 `chrome://extensions` 开启开发者模式，点「加载已解压的扩展程序」，选 `%LOCALAPPDATA%\CodexGeminiBridge\chrome-extension`。
3. 按 [扩展说明](extension.md) 识别并勾选本人要用的账号。一个账号就只勾一个。确认后返回网页看身份、5 小时及每周用量。重开 Codex 即可使用。

更新时退出 Codex，停止旧版手动启动的网关，解压新包后重新运行 Setup.exe 并在 Chrome 重新加载扩展。保留解压文件夹以便修复、再次启动或卸载。需要移除时运行 Uninstall.exe 并确认，最后在 Chrome 移除扩展。
