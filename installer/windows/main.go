//go:build windows

package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"unsafe"
)

func ask(title, body string, flags uintptr) uintptr {
	a, _ := syscall.UTF16PtrFromString(body)
	b, _ := syscall.UTF16PtrFromString(title)
	v, _, _ := syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0, uintptr(unsafe.Pointer(a)), uintptr(unsafe.Pointer(b)), flags)
	return v
}
func main() {
	own, err := os.Executable()
	if err != nil {
		os.Exit(1)
	}
	dir := filepath.Dir(own)
	quiet, confirm, remove, repair := false, false, strings.Contains(strings.ToLower(filepath.Base(own)), "uninstall"), false
	for _, a := range os.Args[1:] {
		switch a {
		case "--no-open":
			quiet = true
		case "--confirm":
			confirm = true
		case "--uninstall":
			remove = true
		case "--repair":
			repair = true
		}
	}
	text := "将为当前用户安装或更新本机网关，备份并合并 Codex 设置，打开设置网页。扩展权限由你确认。"
	if remove {
		text = "卸载本工具并删除本机网关、登录数据和本工具添加的配置？完成后请在 Chrome 中移除扩展。"
	}
	if !quiet && ask("Codex Gemini Bridge", text, 0x24) != 6 {
		return
	}
	args := []string{"-I", "-B", "-X", "utf8", filepath.Join(dir, "installer", "desktop.py")}
	if quiet {
		args = append(args, "--no-open")
	}
	if repair {
		args = append(args, "--repair")
	}
	if remove {
		if quiet && !confirm {
			os.Exit(2)
		}
		args = append(args, "--uninstall", "--confirm")
	}
	cmd := exec.Command(filepath.Join(dir, "runtime", "pythonw.exe"), args...)
	if err := cmd.Run(); err != nil {
		if !quiet {
			ask("安装未完成", "请检查是否已完整解压文件，旧进程是否已退出。", 0x10)
		}
		os.Exit(1)
	}
	if remove && !quiet {
		ask("已卸载", "请在 Chrome 移除配套扩展。", 0x40)
	}
}
