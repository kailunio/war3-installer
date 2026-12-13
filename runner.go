package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"sync"
	"time"

	"github.com/go-gui-org/go-gui/gui"
)

type installEvent struct {
	Kind         string `json:"kind"`
	Step         string `json:"step"`
	Message      string `json:"message"`
	Button       string `json:"button"`
	CancelButton string `json:"cancel_button"`
}

func logPath() string {
	if runtime.GOOS == "darwin" {
		if home, err := os.UserHomeDir(); err == nil {
			return filepath.Join(home, "Library", "Logs", "Warcraft III Installer", "install.log")
		}
	}
	data := os.Getenv("XDG_STATE_HOME")
	if data == "" {
		if home, err := os.UserHomeDir(); err == nil {
			data = filepath.Join(home, ".local", "state")
		} else {
			data = os.TempDir()
		}
	}
	return filepath.Join(data, "war3-arm64", "install.log")
}

func findPython() (string, error) {
	if runtime.GOOS == "darwin" {
		for _, path := range []string{"/opt/homebrew/bin/python3", "/usr/local/bin/python3"} {
			if info, err := os.Stat(path); err == nil && info.Mode().IsRegular() && info.Mode().Perm()&0111 != 0 {
				return path, nil
			}
		}
	}
	python, err := exec.LookPath("python3")
	if err != nil {
		return "", errors.New("系统缺少 Python 3.6 或更高版本")
	}
	return python, nil
}

func runScript(w *gui.Window, source, action, argument, log string) error {
	if _, err := os.Stat(source); err != nil {
		return errors.New("找不到 installer/install.py，请保留发布包的目录结构")
	}
	python, err := findPython()
	if err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Dir(log), 0700); err != nil {
		return err
	}
	file, err := os.OpenFile(log, os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0600)
	if err != nil {
		return err
	}
	defer file.Close()
	fmt.Fprintf(file, "\n%s  %s %s\n", time.Now().Format(time.RFC3339), action, argument)
	recent := &recentOutput{}
	command := exec.Command(python, "-u", source, "--event-fd", "3", argument)
	eventReader, eventWriter, err := os.Pipe()
	if err != nil {
		return err
	}
	defer eventReader.Close()
	defer eventWriter.Close()
	command.ExtraFiles = []*os.File{eventWriter}
	replies, err := command.StdinPipe()
	if err != nil {
		return err
	}
	defer replies.Close()
	command.Stdout = io.MultiWriter(file, recent)
	command.Stderr = command.Stdout
	if err := command.Start(); err != nil {
		return err
	}
	_ = eventWriter.Close()
	eventDone := make(chan struct{})
	go func() {
		defer close(eventDone)
		decoder := json.NewDecoder(eventReader)
		for {
			var event installEvent
			if err := decoder.Decode(&event); err != nil {
				_ = replies.Close()
				_ = eventReader.Close()
				return
			}
			w.QueueCommand(func(w *gui.Window) {
				gui.State[installer](w).applyEvent(event, func(response string) error {
					_, err := io.WriteString(replies, response+"\n")
					return err
				})
				w.InvalidateLayout()
			})
		}
	}()
	done := make(chan error, 1)
	go func() { done <- command.Wait() }()
	ticker := time.NewTicker(300 * time.Millisecond)
	defer ticker.Stop()
	last := ""
	refresh := func() {
		text := recent.snapshot()
		if text == last {
			return
		}
		last = text
		w.QueueCommand(func(w *gui.Window) {
			gui.State[installer](w).lines = text
			w.InvalidateLayout()
		})
	}
	for {
		select {
		case <-ticker.C:
			refresh()
		case err := <-done:
			<-eventDone
			refresh()
			return err
		}
	}
}

type recentOutput struct {
	mu   sync.Mutex
	data []byte
}

func (r *recentOutput) Write(p []byte) (int, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.data = append(r.data, p...)
	if len(r.data) > 32*1024 {
		r.data = append([]byte(nil), r.data[len(r.data)-32*1024:]...)
	}
	return len(p), nil
}

func (r *recentOutput) snapshot() string {
	r.mu.Lock()
	defer r.mu.Unlock()
	return strings.ToValidUTF8(string(r.data), "\uFFFD")
}
