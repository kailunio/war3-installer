package main

import (
	"fmt"
	"os"
	"path/filepath"
	"runtime"

	"github.com/go-gui-org/go-gui/gui"
	"github.com/go-gui-org/go-gui/gui/backend"
	"github.com/go-gui-org/go-gui/gui/backend/soft"
)

func main() {
	if runtime.GOOS == "linux" && os.Getenv("GOGUI_RENDERER") == "" {
		_ = os.Setenv("GOGUI_RENDERER", "soft")
	}
	location, err := os.Executable()
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	if resolved, err := filepath.EvalSymlinks(location); err == nil {
		location = resolved
	}
	dir := filepath.Dir(location)
	if runtime.GOOS == "darwin" && filepath.Base(dir) == "MacOS" {
		dir = filepath.Join(filepath.Dir(dir), "Resources")
	}
	if override := os.Getenv("WAR3_INSTALLER_DIR"); override != "" {
		dir = override
	}
	iconPath := filepath.Join(dir, "installer", "app-icon.png")
	icon, _ := os.ReadFile(iconPath)
	state := &installer{source: filepath.Join(dir, "installer", "install.py"), logPath: logPath()}
	if icon != nil {
		state.icon = iconPath
	}
	if len(os.Args) == 2 {
		state.gamePath = os.Args[1]
	}
	setupTheme()
	window := gui.NewWindow(gui.WindowCfg{
		Title: "魔兽争霸 III 安装器", IconPNG: icon, Width: 1060, Height: 720,
		MinWidth: 920, MinHeight: 640, WMClass: "war3-installer",
		State: state, OnInit: func(w *gui.Window) { w.SetView(view) },
		OnCloseRequest: func(w *gui.Window) {
			if state.running {
				w.Dialog(gui.DialogCfg{Title: "正在" + state.action, Body: "请等本次操作结束后再关闭窗口。"})
				return
			}
			w.Close()
		},
	})
	if out := os.Getenv("WAR3_UI_SCREENSHOT"); out != "" {
		applyDemo(state, os.Getenv("WAR3_UI_DEMO"))
		if err := soft.RenderToPNG(window, 2, out); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		return
	}
	backend.Run(window)
}
