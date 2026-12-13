package main

import (
	glyph "github.com/go-gui-org/go-glyph"
	"github.com/go-gui-org/go-gui/gui"
)

var (
	colBg         = gui.RGB(11, 15, 23)
	colSideTop    = gui.RGB(27, 36, 66)
	colSideBottom = gui.RGB(12, 17, 30)
	colCard       = gui.RGB(20, 27, 43)
	colCardHover  = gui.RGB(27, 36, 56)
	colBorder     = gui.RGB(36, 46, 70)
	colField      = gui.RGB(13, 19, 32)
	colText       = gui.RGB(232, 236, 244)
	colMuted      = gui.RGB(140, 151, 173)
	colFaint      = gui.RGB(92, 103, 126)
	colGold       = gui.RGB(230, 180, 80)
	colGoldHi     = gui.RGB(245, 203, 110)
	colGoldLo     = gui.RGB(196, 148, 52)
	colOnGold     = gui.RGB(30, 20, 4)
	colFrost      = gui.RGB(108, 184, 255)
	colGreen      = gui.RGB(63, 211, 138)
	colRed        = gui.RGB(255, 107, 107)
	colAmber      = gui.RGB(244, 181, 68)
)

func tint(c gui.Color, alpha uint8) gui.Color { return gui.RGBA(c.R, c.G, c.B, alpha) }

func setupTheme() {
	cfg := gui.ThemeDark.Cfg
	cfg.Name = "war3"
	cfg.ColorBackground = colBg
	cfg.ColorPanel = colCard
	cfg.ColorInterior = colField
	cfg.ColorHover = colCardHover
	cfg.ColorBorder = colBorder
	cfg.ColorBorderFocus = colGold
	cfg.ColorAccent = colGold
	cfg.ColorAccentHover = colGoldHi
	cfg.ColorAccentPressed = colGoldLo
	cfg.ColorTextOnAccent = colOnGold
	cfg.ColorSelect = tint(colGold, 90)
	cfg.ColorSuccess = colGreen
	cfg.ColorWarning = colAmber
	cfg.ColorError = colRed
	cfg.ColorTextSecondary = colMuted
	cfg.ColorTextPlaceholder = colFaint
	cfg.TextStyleDef.Color = colText
	gui.SetTheme(gui.ThemeMaker(cfg))
}

func style(size float32, c gui.Color, bold bool) gui.TextStyle {
	s := gui.CurrentTheme().TextStyleBody
	s.Size, s.Color = size, c
	if bold {
		s.Typeface = glyph.TypefaceBold
	}
	return s
}

func txt(text string, size float32, c gui.Color, bold bool) gui.View {
	return gui.Text(gui.TextCfg{Text: text, TextStyle: style(size, c, bold)})
}

func para(text string, size float32, c gui.Color) gui.View {
	return gui.Text(gui.TextCfg{Text: text, TextStyle: style(size, c, false), Mode: gui.TextModeWrap})
}

func icon(glyphText string, size float32, c gui.Color) gui.View {
	s := gui.CurrentTheme().TextStyleIconSmall
	s.Size, s.Color = size, c
	return gui.Text(gui.TextCfg{Text: glyphText, TextStyle: s})
}

func row(spacing float32, content ...gui.View) gui.View {
	return gui.Row(gui.ContainerCfg{Padding: gui.PaddingNone, SizeBorder: gui.NoBorder,
		Spacing: gui.SpacingPx(spacing), VAlign: gui.VAlignMiddle, Content: content})
}

func fillRow(spacing float32, content ...gui.View) gui.View {
	return gui.Row(gui.ContainerCfg{Padding: gui.PaddingNone, SizeBorder: gui.NoBorder, Sizing: gui.FillFit,
		Spacing: gui.SpacingPx(spacing), VAlign: gui.VAlignMiddle, Content: content})
}

func col(spacing float32, content ...gui.View) gui.View {
	return gui.Column(gui.ContainerCfg{Padding: gui.PaddingNone, SizeBorder: gui.NoBorder,
		Spacing: gui.SpacingPx(spacing), Content: content})
}

func fillCol(spacing float32, content ...gui.View) gui.View {
	return gui.Column(gui.ContainerCfg{Padding: gui.PaddingNone, SizeBorder: gui.NoBorder, Sizing: gui.FillFit,
		Spacing: gui.SpacingPx(spacing), Content: content})
}

func hspacer() gui.View {
	return gui.Row(gui.ContainerCfg{Padding: gui.PaddingNone, SizeBorder: gui.NoBorder, Sizing: gui.FillFit})
}

func vspacer() gui.View {
	return gui.Column(gui.ContainerCfg{Padding: gui.PaddingNone, SizeBorder: gui.NoBorder, Sizing: gui.FillFill})
}

func gap(px float32) gui.View {
	return gui.Column(gui.ContainerCfg{Padding: gui.PaddingNone, SizeBorder: gui.NoBorder,
		Sizing: gui.FixedFixed, Width: 1, Height: px})
}

func card(spacing float32, sizing gui.Sizing, content ...gui.View) gui.View {
	return gui.Column(gui.ContainerCfg{
		Color: colCard, ColorBorder: colBorder, SizeBorder: gui.BorderPx(1), Radius: gui.RadiusPx(14),
		Padding: gui.PadAll(20), Spacing: gui.SpacingPx(spacing), Sizing: sizing, Content: content,
	})
}

func badge(glyphText, text string, c gui.Color) gui.View {
	return gui.Row(gui.ContainerCfg{
		Color: tint(c, 24), ColorBorder: tint(c, 90), SizeBorder: gui.BorderPx(1), Radius: gui.RadiusPx(20),
		Padding: gui.PadVH(5, 12), Spacing: gui.SpacingPx(7), VAlign: gui.VAlignMiddle,
		Content: []gui.View{icon(glyphText, 12, c), txt(text, 12, c, true)},
	})
}

func iconTile(glyphText string, size float32, c gui.Color) gui.View {
	return gui.Column(gui.ContainerCfg{
		Color: tint(c, 30), ColorBorder: tint(c, 70), SizeBorder: gui.BorderPx(1), Radius: gui.RadiusPx(size * 0.28),
		Sizing: gui.FixedFixed, Width: size, Height: size, Padding: gui.PaddingNone,
		HAlign: gui.HAlignCenter, VAlign: gui.VAlignMiddle,
		Content: []gui.View{icon(glyphText, size*0.45, c)},
	})
}

type buttonKind int

const (
	buttonPrimary buttonKind = iota
	buttonSecondary
	buttonGhost
	buttonDanger
)

type buttonSpec struct {
	id, label, glyph string
	kind             buttonKind
	large, disabled  bool
	onClick          func(gui.EventCtx)
}

func button(b buttonSpec) gui.View {
	fg, colors := colText, gui.ColorSet{Base: colCard, Hover: colCardHover, Click: colField, Border: colBorder, Disabled: colCard}
	switch b.kind {
	case buttonPrimary:
		fg = colOnGold
		colors = gui.ColorSet{Base: colGold, Hover: colGoldHi, Click: colGoldLo, Border: colGoldHi, Disabled: tint(colGold, 110)}
	case buttonGhost:
		fg = colMuted
		colors = gui.ColorSet{Base: gui.ColorTransparent, Hover: colCardHover, Click: colField, Border: gui.ColorTransparent, Disabled: gui.ColorTransparent}
	case buttonDanger:
		fg = colRed
		colors = gui.ColorSet{Base: gui.ColorTransparent, Hover: tint(colRed, 28), Click: tint(colRed, 50), Border: tint(colRed, 70), Disabled: gui.ColorTransparent}
	}
	if b.disabled {
		fg = tint(fg, 120)
	}
	size, pad := float32(13), gui.PadVH(9, 16)
	if b.large {
		size, pad = 15, gui.PadVH(12, 28)
	}
	content := []gui.View{txt(b.label, size, fg, true)}
	if b.glyph != "" {
		content = append([]gui.View{icon(b.glyph, size, fg)}, content...)
	}
	return gui.Button(gui.ButtonCfg{
		ID: b.id, Colors: colors, SizeBorder: gui.BorderPx(1), Radius: gui.RadiusPx(10), Padding: pad,
		Disabled: b.disabled, OnClick: b.onClick,
		Content: []gui.View{row(8, content...)},
	})
}
