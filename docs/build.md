# 构建发行包

需要完整子模块、Git、Go 和 Python。Mac 通用包还需要 Apple 命令行工具。以下命令在仓库根目录执行。

```sh
git submodule update --init --recursive
sh scripts/build-gateway.sh
python3 -I -B -m unittest discover -s tests -v
sh scripts/build-gateway.sh windows
sh scripts/build-gateway.sh macos
python3 -I -B scripts/package_windows.py
python3 -I -B scripts/package_macos.py
```

两份 ZIP 和 SHA256SUMS.txt 位于 dist。请按上面的顺序打包，最后一条命令写入两份校验值。打包脚本只读取明确列出的文件和固定版本的依赖。打包时检查 Python 嵌入包、Tomli 以及上游扩展组件的 SHA-256。不要在发布包中放入由安装器在本机生成的扩展目录。

Mac 包包含 arm64 和 x86_64 两种架构。用本机临时签名检查二进制完整性，不代表通过 Apple 公证。Windows 包适用于 x64，未做商业签名。发布前请在独立的临时用户目录检查配置合并、卸载、回滚、扩展配对和未经授权访问的拒绝行为。
