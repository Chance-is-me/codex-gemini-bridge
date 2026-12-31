import Foundation
import AppKit

let bundle = Bundle.main
let resource = bundle.resourceURL!
let values = Set(CommandLine.arguments.dropFirst())
var remove = values.contains("--uninstall") || bundle.bundleIdentifier?.hasSuffix(".remove")==true
let quiet = values.contains("--no-open")
if !quiet {
    let app=NSApplication.shared
    app.setActivationPolicy(.accessory)
    app.activate(ignoringOtherApps:true)
    let notice=NSAlert()
    notice.messageText = remove ? "卸载 Codex Gemini Bridge？" : "连接 Codex 和 Gemini"
    notice.informativeText = remove ? "将移除本工具添加的配置、启动项、本机网关和本机登录数据。请自行在 Chrome 中移除扩展。此操作无法撤销。" : "将在当前用户目录安装或更新，备份并合并 Codex 规则，启动本机网关，打开设置网页。浏览器登录和扩展授权由你确认。"
    notice.addButton(withTitle: remove ? "确认卸载" : "安装或打开")
    notice.addButton(withTitle: "取消")
    if !remove {notice.addButton(withTitle:"卸载…")}
    let response=notice.runModal()
    if response == .alertThirdButtonReturn {
        let confirmation=NSAlert()
        confirmation.messageText="卸载并移除本机数据？"
        confirmation.informativeText="将移除本工具安装的配置、网关和本机登录数据。无法撤销，请在 Chrome 中另行移除扩展。"
        confirmation.addButton(withTitle:"取消")
        confirmation.addButton(withTitle:"确认卸载")
        if confirmation.runModal() != .alertSecondButtonReturn {exit(0)}
        remove=true
    } else if response != .alertFirstButtonReturn {exit(0)}
}
let proc = Process()
proc.executableURL=resource.appendingPathComponent("runtime/bin/python3.13")
var args=["-I","-B","-X","utf8",resource.appendingPathComponent("installer/desktop.py").path]
if quiet { args.append("--no-open") }
if values.contains("--repair"){args.append("--repair")}
if remove {
    if quiet && !values.contains("--confirm"){exit(2)}
    args+=["--uninstall","--confirm"]
}
proc.arguments=args
do {
    try proc.run()
    proc.waitUntilExit()
    if proc.terminationStatus==0 && remove && !quiet {
        let notice=NSAlert(); notice.messageText="已卸载。请在 Chrome 中移除配套扩展。";notice.runModal()
    }
    exit(proc.terminationStatus)
} catch {
    if !quiet {let notice=NSAlert();notice.messageText="无法启动内置运行环境，请重新解压完整安装包。";notice.runModal()}
    exit(1)
}
