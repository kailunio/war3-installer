package main

import (
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"

	"github.com/go-gui-org/go-gui/gui"
)

type stepState int

const (
	stepPending stepState = iota
	stepRunning
	stepWaiting
	stepDone
	stepFailed
	stepCancelled
)

type noticeKind int

const (
	noticeNone noticeKind = iota
	noticeInfo
	noticeSuccess
	noticeWarning
	noticeError
)

type installStep struct {
	id, title, hint string
	state           stepState
}

type installer struct {
	source   string
	icon     string
	gamePath string
	logPath  string
	lines    string
	running  bool
	action   string
	finished bool
	steps    []installStep
	prompt   *installEvent
	reply    func(string) error
	notice   string
	kind     noticeKind
	showLog  bool
}

func isMac() bool { return runtime.GOOS == "darwin" }

func installSteps() []installStep {
	runtimeHint := "Box64 0.4.4+ 与 x86-64 Wine 11.0+"
	if isMac() {
		runtimeHint = "Rosetta 2 与 Wine 11.0+"
	}
	return []installStep{
		{id: "check", title: "检查游戏目录", hint: "确认 War3.exe 和游戏数据"},
		{id: "runtime", title: "准备运行时", hint: runtimeHint},
		{id: "shortcut", title: "创建启动入口", hint: "独立 Wine 配置与快捷方式"},
	}
}

func uninstallSteps() []installStep {
	return []installStep{{id: "remove", title: "卸载启动程序", hint: "移除快捷方式与独立 Wine 配置"}}
}

func (s *installer) stepTitle(id string) string {
	for _, step := range s.steps {
		if step.id == id {
			return step.title
		}
	}
	return ""
}

func (s *installer) step(id string) *installStep {
	for i := range s.steps {
		if s.steps[i].id == id {
			return &s.steps[i]
		}
	}
	return nil
}

func (s *installer) current() *installStep {
	for i := len(s.steps) - 1; i >= 0; i-- {
		if s.steps[i].state != stepPending {
			return &s.steps[i]
		}
	}
	return nil
}

func (s *installer) progress() float32 {
	if len(s.steps) == 0 {
		return 0
	}
	var done float32
	for _, step := range s.steps {
		switch step.state {
		case stepDone:
			done++
		case stepRunning, stepWaiting:
			done += 0.5
		}
	}
	return done / float32(len(s.steps))
}

func (s *installer) applyEvent(event installEvent, reply func(string) error) {
	step := s.step(event.Step)
	if step == nil {
		if event.Kind != "start" {
			return
		}
		s.steps = append(s.steps, installStep{id: event.Step, title: event.Message})
		step = &s.steps[len(s.steps)-1]
	}
	switch event.Kind {
	case "start", "resume":
		step.state = stepRunning
	case "confirm":
		step.state = stepWaiting
		s.prompt, s.reply = &event, reply
	case "done":
		step.state = stepDone
	case "cancelled":
		step.state = stepCancelled
	case "failed":
		step.state = stepFailed
		s.setNotice(noticeError, event.Message)
		s.prompt, s.reply = nil, nil
	}
}

func (s *installer) setNotice(kind noticeKind, text string) {
	s.kind, s.notice = kind, text
}

func answer(w *gui.Window, s *installer, response string) {
	if s.prompt == nil {
		return
	}
	if err := s.reply(response); err != nil {
		s.setNotice(noticeError, "安装脚本已经停止。")
	}
	s.prompt, s.reply = nil, nil
	w.InvalidateLayout()
}

func pickGame(w *gui.Window, s *installer) {
	w.NativeOpenDialog(gui.NativeOpenDialogCfg{
		Title:   "选择已解压目录里的 War3.exe",
		Filters: []gui.NativeFileFilter{{Name: "Windows 可执行文件", Extensions: []string{"exe"}}},
		OnDone: func(result gui.NativeDialogResult, w *gui.Window) {
			if paths := result.PathStrings(); len(paths) > 0 {
				s.gamePath = paths[0]
				if s.kind == noticeWarning {
					s.setNotice(noticeNone, "")
				}
			} else if result.ErrorMessage != "" {
				s.setNotice(noticeWarning, "文件选择器不可用，可以直接把 War3.exe 的完整路径粘贴到输入框。")
			}
			w.InvalidateLayout()
		},
	})
}

func validateGame(path string) (string, string) {
	trimmed := strings.TrimSpace(path)
	if trimmed == "" {
		return "", "请先选择游戏目录里的 War3.exe。"
	}
	abs, err := filepath.Abs(trimmed)
	if err != nil {
		return "", "路径无效，请重新选择 War3.exe。"
	}
	if !strings.EqualFold(filepath.Base(abs), "War3.exe") {
		return "", "请选择已解压游戏目录里的 War3.exe，而不是其他文件。"
	}
	if info, err := os.Stat(abs); err != nil || !info.Mode().IsRegular() {
		return "", "找不到这个 War3.exe，请核对路径。"
	}
	return abs, ""
}

func startInstall(w *gui.Window, s *installer) {
	if s.running {
		return
	}
	gamePath, problem := validateGame(s.gamePath)
	if problem != "" {
		s.setNotice(noticeWarning, problem)
		w.InvalidateLayout()
		return
	}
	s.gamePath = gamePath
	runAction(w, s, "安装", gamePath, installSteps(), installedNotice())
}

func startUninstall(w *gui.Window, s *installer) {
	runAction(w, s, "卸载", "--uninstall", uninstallSteps(), "卸载完成。")
}

func runAction(w *gui.Window, s *installer, action, argument string, steps []installStep, success string) {
	if s.running {
		return
	}
	s.running, s.finished, s.action, s.lines = true, false, action, ""
	s.steps, s.prompt, s.reply = steps, nil, nil
	s.setNotice(noticeNone, "")
	w.InvalidateLayout()
	source, log := s.source, s.logPath
	go func() {
		err := runScript(w, source, action, argument, log)
		w.QueueCommand(func(w *gui.Window) {
			state := gui.State[installer](w)
			state.running, state.finished = false, true
			state.prompt, state.reply = nil, nil
			var exitErr *exec.ExitError
			switch {
			case err == nil:
				state.setNotice(noticeSuccess, success)
			case errors.As(err, &exitErr) && exitErr.ExitCode() == 2:
				state.setNotice(noticeInfo, "已取消"+action+"，没有做进一步改动。")
			case state.kind != noticeError:
				state.setNotice(noticeError, err.Error())
			}
			if state.kind == noticeError {
				state.showLog = true
			}
			w.InvalidateLayout()
		})
	}()
}

func installedNotice() string {
	if isMac() {
		return "快捷方式「魔兽争霸 III」已放进启动台（应用程序），桌面上也有一个。"
	}
	return "快捷方式「魔兽争霸 III」已放进应用菜单，桌面上也有一个。"
}

func launchGame(w *gui.Window, s *installer) {
	home, _ := os.UserHomeDir()
	var command *exec.Cmd
	if isMac() {
		command = exec.Command("open", filepath.Join(home, "Applications", "魔兽争霸 III.app"))
	} else {
		data := os.Getenv("XDG_DATA_HOME")
		if data == "" {
			data = filepath.Join(home, ".local", "share")
		}
		command = exec.Command("python3", filepath.Join(data, "war3-arm64", "launch.py"))
	}
	if err := command.Start(); err != nil {
		s.setNotice(noticeError, "启动失败："+err.Error())
	} else {
		go command.Wait()
		s.setNotice(noticeSuccess, "游戏正在启动… "+installedNotice())
	}
	w.InvalidateLayout()
}
