package main

import (
	"fmt"
	"path/filepath"
	"strings"

	"github.com/go-gui-org/go-gui/gui"
)

func view(w *gui.Window) gui.View {
	s := gui.State[installer](w)
	return gui.Row(gui.ContainerCfg{
		Sizing: gui.FillFill, Padding: gui.PaddingNone, SizeBorder: gui.NoBorder, Spacing: gui.NoSpacing, Color: colBg,
		Content: []gui.View{sidebar(s), mainPanel(s)},
	})
}

func sidebar(s *installer) gui.View {
	steps := s.steps
	if len(steps) == 0 {
		steps = installSteps()
	}
	list := make([]gui.View, 0, len(steps)*2)
	for i, step := range steps {
		if i > 0 {
			list = append(list, connector(steps[i-1].state == stepDone))
		}
		list = append(list, stepRow(i, step, s.running || s.finished))
	}
	return gui.Column(gui.ContainerCfg{
		Sizing: gui.FixedFill, Width: 300, Padding: gui.PadAll(26), SizeBorder: gui.NoBorder, Spacing: gui.NoSpacing,
		Gradient: &gui.GradientDef{Direction: gui.GradientToBottom, Stops: []gui.GradientStop{
			{Color: colSideTop, Pos: 0}, {Color: colSideBottom, Pos: 1},
		}},
		Content: []gui.View{
			brand(s),
			gap(30),
			txt("安装进度", 11, colFaint, true),
			gap(12),
			fillCol(0, list...),
			vspacer(),
			environment(),
		},
	})
}

func brand(s *installer) gui.View {
	logo := iconTile(gui.IconGamepad, 52, colGold)
	if s.icon != "" {
		logo = gui.Image(gui.ImageCfg{Src: s.icon, Width: 64, Height: 64})
	}
	return row(10, logo, col(4,
		txt("魔兽争霸 III", 20, colText, true),
		txt("冰封王座 · ARM64 安装器", 12, colMuted, false),
	))
}

func connector(done bool) gui.View {
	c := colBorder
	if done {
		c = tint(colGold, 160)
	}
	return gui.Row(gui.ContainerCfg{
		Padding: gui.PadVH(0, 27), SizeBorder: gui.NoBorder,
		Content: []gui.View{gui.Column(gui.ContainerCfg{
			Sizing: gui.FixedFixed, Width: 2, Height: 14, Padding: gui.PaddingNone, SizeBorder: gui.NoBorder,
			Color: c, Radius: gui.RadiusPx(1),
		})},
	})
}

func stepRow(index int, step installStep, active bool) gui.View {
	var (
		fill, ring, fg gui.Color
		mark           gui.View
		status         string
		statusColor    = colMuted
	)
	titleColor := colText
	switch step.state {
	case stepRunning:
		fill, ring, fg, status, statusColor = tint(colGold, 40), colGold, colGold, "进行中…", colGold
		mark = icon(gui.IconSync, 14, fg)
	case stepWaiting:
		fill, ring, fg, status, statusColor = colGold, colGoldHi, colOnGold, "等待你确认", colGold
		mark = icon(gui.IconBell, 14, fg)
	case stepDone:
		fill, ring, fg, status, statusColor = tint(colGreen, 40), tint(colGreen, 180), colGreen, "已完成", colGreen
		mark = icon(gui.IconCheck, 14, fg)
	case stepFailed:
		fill, ring, fg, status, statusColor = tint(colRed, 40), colRed, colRed, "失败", colRed
		mark = icon(gui.IconClose, 13, fg)
	case stepCancelled:
		fill, ring, fg, status = colField, colBorder, colMuted, "已取消"
		mark = icon(gui.IconMinus, 13, fg)
	default:
		fill, ring, fg = colField, colBorder, colFaint
		mark = txt(fmt.Sprint(index+1), 13, fg, true)
		titleColor = colMuted
		if active {
			status = "等待中"
		}
	}
	if status == "" {
		status = step.hint
	}
	highlight := gui.ColorTransparent
	if step.state == stepRunning || step.state == stepWaiting {
		highlight = tint(colGold, 18)
	}
	return gui.Row(gui.ContainerCfg{
		Sizing: gui.FillFit, Padding: gui.PadVH(9, 12), SizeBorder: gui.NoBorder, Radius: gui.RadiusPx(12),
		Color: highlight, Spacing: gui.SpacingPx(14), VAlign: gui.VAlignMiddle,
		Content: []gui.View{
			gui.Circle(gui.ContainerCfg{
				Sizing: gui.FixedFixed, Width: 32, Height: 32, Padding: gui.PaddingNone,
				Color: fill, ColorBorder: ring, SizeBorder: gui.BorderPx(1.5),
				HAlign: gui.HAlignCenter, VAlign: gui.VAlignMiddle, Content: []gui.View{mark},
			}),
			col(3, txt(step.title, 14, titleColor, true), txt(status, 12, statusColor, false)),
		},
	})
}

func environment() gui.View {
	items := [][2]string{
		{"运行时", "Box64 0.4.4+ · Wine 11.0+"},
		{"图形", "OpenGL · Mesa / NVIDIA EGL"},
		{"显示", "1920×1080 全屏"},
	}
	if isMac() {
		items = [][2]string{
			{"运行时", "Rosetta 2 · Wine 11.0"},
			{"图形", "OpenGL"},
			{"显示", "无边框铺满屏幕"},
		}
	}
	rows := []gui.View{txt("运行环境", 11, colFaint, true)}
	for _, item := range items {
		rows = append(rows, fillRow(8, txt(item[0], 12, colFaint, false), hspacer(), txt(item[1], 12, colMuted, false)))
	}
	return gui.Column(gui.ContainerCfg{
		Sizing: gui.FillFit, Padding: gui.PadAll(14), Spacing: gui.SpacingPx(9), Radius: gui.RadiusPx(12),
		Color: gui.RGBA(0, 0, 0, 60), ColorBorder: tint(colBorder, 160), SizeBorder: gui.BorderPx(1),
		Content: rows,
	})
}

func mainPanel(s *installer) gui.View {
	content := []gui.View{header(s)}
	if s.running || s.finished {
		content = append(content, progress(s))
	}
	content = append(content, gameCard(s))
	if s.notice != "" {
		content = append(content, noticeBanner(s))
	}
	content = append(content, logCard(s))
	if !s.logExpanded() {
		content = append(content, vspacer())
	}
	content = append(content, footer(s))
	return gui.Column(gui.ContainerCfg{
		Sizing: gui.FillFill, Padding: gui.PadVH(30, 34), SizeBorder: gui.NoBorder,
		Spacing: gui.SpacingPx(18), Content: content,
	})
}

func headline(s *installer) (string, string) {
	switch {
	case s.prompt != nil:
		return "需要你确认", s.stepTitle(s.prompt.Step) + " · 请在运行日志里确认"
	case s.running:
		if step := s.current(); step != nil {
			return "正在" + s.action + "…", step.title + " · " + step.hint
		}
		return "正在" + s.action + "…", "正在启动安装脚本"
	case s.finished && s.kind == noticeSuccess:
		if s.action == "卸载" {
			return "卸载完成", "安装器创建的启动入口和独立 Wine 配置已移除。"
		}
		return "安装完成", "点击「启动游戏」开始，以后也可以从快捷方式启动。"
	case s.finished && s.kind == noticeError:
		return s.action + "失败", "可以查看下方日志，修正后再试一次。"
	case s.finished:
		return "已取消", "没有做进一步改动。"
	}
	return "准备安装", "选择已解压的经典版《冰封王座》中的 War3.exe，游戏文件会留在原目录。"
}

func header(s *installer) gui.View {
	title, subtitle := headline(s)
	platform := badge(gui.IconDesktop, "ARM64 Linux", colFrost)
	if isMac() {
		platform = badge(gui.IconLaptop, "Apple Silicon · macOS", colFrost)
	}
	eyebrow := style(11, colGold, true)
	eyebrow.LetterSpacing = 2
	return fillRow(16,
		gui.Column(gui.ContainerCfg{Sizing: gui.FillFit, Padding: gui.PaddingNone, SizeBorder: gui.NoBorder,
			Spacing: gui.SpacingPx(6), Content: []gui.View{
				gui.Text(gui.TextCfg{Text: "WARCRAFT III · THE FROZEN THRONE", TextStyle: eyebrow}),
				txt(title, 28, colText, true),
				para(subtitle, 14, colMuted),
			}}),
		platform,
	)
}

func progress(s *installer) gui.View {
	done := 0
	for _, step := range s.steps {
		if step.state == stepDone {
			done++
		}
	}
	bar := colGold
	switch s.kind {
	case noticeError:
		bar = colRed
	case noticeSuccess:
		bar = colGreen
	}
	return fillRow(14,
		gui.ProgressBar(gui.ProgressBarCfg{ID: "progress", Percent: s.progress(), Sizing: gui.FillFixed,
			Height: 6, Radius: gui.RadiusPx(3), Color: colField, ColorBar: bar}),
		txt(fmt.Sprintf("%d / %d", done, len(s.steps)), 12, colMuted, true),
	)
}

func gameCard(s *installer) gui.View {
	hint := "直接使用原目录，不复制游戏文件"
	if s.gamePath != "" {
		hint = filepath.Dir(s.gamePath)
	}
	return card(14, gui.FillFit,
		fillRow(14,
			iconTile(gui.IconFolderOpen, 40, colGold),
			gui.Column(gui.ContainerCfg{Sizing: gui.FillFit, Padding: gui.PaddingNone, SizeBorder: gui.NoBorder,
				Spacing: gui.SpacingPx(4), Content: []gui.View{
					txt("游戏位置", 15, colText, true),
					gui.Text(gui.TextCfg{Text: hint, TextStyle: style(12, colMuted, false), Clip: true, Sizing: gui.FillFit}),
				}}),
		),
		fillRow(10,
			gui.Input(gui.InputCfg{
				ID: "gamePath", Text: s.gamePath, Placeholder: "/游戏目录/War3.exe",
				Sizing: gui.FillFixed, Height: 42, Disabled: s.running, Radius: gui.RadiusPx(10),
				TextStyle:     style(13, colText, false),
				Colors:        gui.ColorSet{Base: colField, Border: colBorder, BorderFocus: colGold, Hover: colField, Focus: colField},
				OnTextChanged: func(text string, _ gui.EventCtx) { s.gamePath = text },
			}),
			button(buttonSpec{id: "choose", label: "浏览…", glyph: gui.IconFolder, kind: buttonSecondary,
				disabled: s.running, onClick: func(ctx gui.EventCtx) { pickGame(ctx.Window, s) }}),
		),
	)
}

func promptBar(s *installer) gui.View {
	p := s.prompt
	cancel := p.CancelButton
	if cancel == "" {
		cancel = "取消安装"
	}
	stepLabel := "等待确认"
	for i, step := range s.steps {
		if step.id == p.Step {
			stepLabel = fmt.Sprintf("第 %d 步 · %s · 等待确认", i+1, step.title)
		}
	}
	return gui.Row(gui.ContainerCfg{
		Sizing: gui.FillFit, Padding: gui.PadVH(12, 14), Spacing: gui.SpacingPx(12), Radius: gui.RadiusPx(10),
		Color: tint(colGold, 26), ColorBorder: tint(colGold, 150), SizeBorder: gui.BorderPx(1), VAlign: gui.VAlignMiddle,
		Content: []gui.View{
			icon(gui.IconBell, 16, colGold),
			gui.Column(gui.ContainerCfg{Sizing: gui.FillFit, Padding: gui.PaddingNone, SizeBorder: gui.NoBorder,
				Spacing: gui.SpacingPx(3), Content: []gui.View{
					txt(stepLabel, 11, colGold, true),
					para(p.Message, 14, colText),
				}}),
			button(buttonSpec{id: "cancel-step", label: cancel, kind: buttonGhost,
				onClick: func(ctx gui.EventCtx) { answer(ctx.Window, s, "cancel") }}),
			button(buttonSpec{id: "confirm-step", label: p.Button, glyph: gui.IconArrowRight, kind: buttonPrimary,
				onClick: func(ctx gui.EventCtx) { answer(ctx.Window, s, "continue") }}),
		},
	})
}

func noticeBanner(s *installer) gui.View {
	c, glyphText := colFrost, gui.IconInfo
	switch s.kind {
	case noticeSuccess:
		c, glyphText = colGreen, gui.IconCheckCircle
	case noticeWarning:
		c, glyphText = colAmber, gui.IconWarning
	case noticeError:
		c, glyphText = colRed, gui.IconClose
	}
	return gui.Row(gui.ContainerCfg{
		Sizing: gui.FillFit, Padding: gui.PadVH(14, 16), Spacing: gui.SpacingPx(12), Radius: gui.RadiusPx(12),
		Color: tint(c, 26), ColorBorder: tint(c, 110), SizeBorder: gui.BorderPx(1), VAlign: gui.VAlignMiddle,
		Content: []gui.View{icon(glyphText, 16, c), para(s.notice, 14, colText)},
	})
}

func lastLine(text string) string {
	lines := strings.Split(strings.TrimRight(text, "\n"), "\n")
	for i := len(lines) - 1; i >= 0; i-- {
		if line := strings.TrimSpace(lines[i]); line != "" {
			return line
		}
	}
	return ""
}

func (s *installer) logExpanded() bool { return s.showLog || s.prompt != nil }

func logCard(s *installer) gui.View {
	head := []gui.View{icon(gui.IconTerminal, 14, colMuted), txt("运行日志", 14, colText, true), hspacer()}
	if s.prompt == nil {
		toggle, glyphText := "展开", gui.IconDropDown
		if s.showLog {
			toggle, glyphText = "收起", gui.IconDropUp
		}
		head = append(head, button(buttonSpec{id: "toggle-log", label: toggle, glyph: glyphText, kind: buttonGhost,
			onClick: func(ctx gui.EventCtx) { s.showLog = !s.showLog; ctx.Window.InvalidateLayout() }}))
	} else {
		head = append(head, badge(gui.IconBell, "需要你确认", colGold))
	}
	mono := gui.CurrentTheme().TextStyleCodeSmall
	mono.Color = colMuted
	if !s.logExpanded() {
		preview := lastLine(s.lines)
		if preview == "" {
			preview = "安装输出会显示在这里"
		}
		return gui.Column(gui.ContainerCfg{
			Sizing: gui.FillFit, Padding: gui.PadVH(12, 18), Spacing: gui.SpacingPx(6), Radius: gui.RadiusPx(14),
			Color: colCard, ColorBorder: colBorder, SizeBorder: gui.BorderPx(1),
			Content: []gui.View{fillRow(10, head...), gui.Text(gui.TextCfg{Text: preview, TextStyle: mono, Clip: true, Sizing: gui.FillFit})},
		})
	}
	mono.Color = gui.RGB(190, 198, 214)
	border := colBorder
	if s.prompt != nil {
		border = tint(colGold, 120)
	}
	content := []gui.View{
		fillRow(10, head...),
		gui.Input(gui.InputCfg{
			ID: "log", Text: s.lines, Placeholder: "安装输出会显示在这里",
			Sizing: gui.FillFill, Mode: gui.InputMultiline, Scrollable: true, ReadOnly: true, MinHeight: 120,
			TextStyle: mono, Radius: gui.RadiusPx(10),
			Colors: gui.ColorSet{Base: colField, Border: colBorder, BorderFocus: colBorder, Hover: colField, Focus: colField},
		}),
	}
	if s.prompt != nil {
		content = append(content, promptBar(s))
	}
	content = append(content, gui.Text(gui.TextCfg{ID: "log-path", Text: "日志文件：" + s.logPath, Focusable: true,
		TextStyle: style(11, colFaint, false)}))
	return gui.Column(gui.ContainerCfg{
		Sizing: gui.FillFill, Padding: gui.PadVH(12, 18), Spacing: gui.SpacingPx(10), Radius: gui.RadiusPx(14),
		Color: colCard, ColorBorder: border, SizeBorder: gui.BorderPx(1), Content: content,
	})
}

func footer(s *installer) gui.View {
	label, glyphText := "安装启动程序", gui.IconDownload
	onClick := func(ctx gui.EventCtx) { startInstall(ctx.Window, s) }
	switch {
	case s.running:
		label, glyphText = "正在"+s.action+"…", gui.IconSync
	case s.finished && s.action == "安装" && s.kind == noticeSuccess:
		label, glyphText = "启动游戏", gui.IconPlay
		onClick = func(ctx gui.EventCtx) { launchGame(ctx.Window, s) }
	case s.finished && s.action == "安装" && s.kind == noticeError:
		label, glyphText = "重试安装", gui.IconSync
	}
	return fillRow(12,
		button(buttonSpec{id: "uninstall", label: "卸载启动程序", glyph: gui.IconTrash, kind: buttonDanger,
			disabled: s.running, onClick: func(ctx gui.EventCtx) { startUninstall(ctx.Window, s) }}),
		hspacer(),
		button(buttonSpec{id: "install", label: label, glyph: glyphText, kind: buttonPrimary, large: true,
			disabled: s.running, onClick: onClick}),
	)
}
