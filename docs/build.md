# 开发者构建说明

普通用户直接使用 [发行包](https://github.com/Chance-is-me/codex-gemini-bridge/releases/latest)。以下为维护者在 Mac 上构建三个平台所用的步骤，需要 Git、Go 1.26.8+、Python 3.12+、Node 和 Apple 命令行工具。

```sh
git submodule update --init --recursive
sh scripts/build-gateway.sh
python3 -I -B -m unittest discover -s tests -v
node tests/menu.cjs
bash installer/build.sh
```

输出在 dist。打包程序从锁定版本的 Astral Python 和 Python.org 下载运行环境，验证 SHA-256 后按架构内嵌。配套扩展复用上游固定版本的同步后台，`extension/desktop` 负责用户授权和菜单，`installer` 处理安装、迁移、修复与删除，`dashboard` 提供本机状态页。

发布时只选择 SHA256SUMS.txt 中的三个 ZIP 和校验文件。不要上传 dist 中其他中间文件，不要包含个人安装目录。旧版 macos、windows 目录及兼容脚本保留用于升级与回归测试，桌面发行版使用 installer 下的入口。Chrome 商店上架和自动更新尚未包含。
