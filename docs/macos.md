# Mac 安装与更新

[Apple Silicon 版](https://github.com/Chance-is-me/codex-gemini-bridge/releases/latest/download/codex-gemini-bridge-macos-apple-silicon.zip) · [Intel 版](https://github.com/Chance-is-me/codex-gemini-bridge/releases/latest/download/codex-gemini-bridge-macos-intel.zip)

1. macOS 12 及以上，先装好 Codex 和 Chrome。解压，双击 Codex Gemini Bridge.app，确认「安装或打开」。已有设置会备份再合并。不需要终端、Python、Go 或 Git。Mac 包是临时签名，未公证。若被系统阻止，请核对发行来源，不要禁用安全功能。
2. 按安装网页指引，在 Chrome 加载本机生成的扩展。文件夹选择器中按 ⇧⌘G 粘贴 `~/.local/share/codex-gemini-bridge/chrome-extension`。
3. 在扩展里识别本人账号，勾选后确认，再看用量页的验证结果。未登录或菜单没有展开时，请先在 Gemini 首页确认登录并展开头像菜单。详见 [扩展说明](extension.md)。

日常收藏安装器打开的网页。选择登录自启后，下次开机不需要再运行安装器。未开启时重开下载的程序即可启动服务，建议保留安装包。

更新时先退出 Codex，关闭手动运行的旧版网关，下载新包再打开。升级成功后，在 Chrome 点“重新加载”。若需卸载，再次打开同一安装器点「卸载…」并确认，最后在 Chrome 移除扩展。浏览器扩展在专用个人资料中使用更安全，不要复制本机数据目录。
