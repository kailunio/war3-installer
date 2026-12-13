package main

// applyDemo fills the state with a representative screen for
// WAR3_UI_SCREENSHOT renders, so the layout can be reviewed without
// running an installation.
func applyDemo(s *installer, name string) {
	if name == "" || name == "idle" {
		return
	}
	s.gamePath = "/Users/player/Games/Warcraft III/War3.exe"
	s.action, s.steps = "安装", installSteps()
	s.lines = "检查系统和已解压的游戏目录\n准备 Wine 和兼容运行时\n新建 Mac 游戏配置: 1280×800 窗口\n运行时校验通过: Wine 11.0\n"
	set := func(states ...stepState) {
		for i, st := range states {
			s.steps[i].state = st
		}
	}
	switch name {
	case "running":
		s.running = true
		set(stepDone, stepRunning)
	case "prompt":
		s.running = true
		set(stepDone, stepWaiting)
		s.prompt = &installEvent{Kind: "confirm", Step: "runtime", Message: "未找到可用的 Wine，将用安装包自带的 Wine Stable 11.0 安装到 ~/Applications。", Button: "安装 Wine", CancelButton: "取消安装"}
	case "done":
		s.finished = true
		set(stepDone, stepDone, stepDone)
		s.setNotice(noticeSuccess, installedNotice())
	case "failed":
		s.finished, s.showLog = true, true
		set(stepDone, stepFailed)
		s.setNotice(noticeError, "自带的 Wine 安装包校验失败，请重新下载安装器。")
	}
}
