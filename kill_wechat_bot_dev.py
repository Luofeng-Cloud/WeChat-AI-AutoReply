import os
import sys
import psutil
import ctypes
from ctypes import wintypes

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

PID_FILE = os.path.join(BASE_DIR, "wechat_bot_dev.pid")


def _hide_standalone_console():
    """仅当独立双击新建独占控制台窗口时隐藏黑框，不隐藏用户在已有终端里调用时的宿主控制台"""
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        u32 = ctypes.WinDLL("user32", use_last_error=True)
        k32.GetConsoleWindow.restype = wintypes.HWND
        k32.GetConsoleProcessList.argtypes = [ctypes.POINTER(wintypes.DWORD), wintypes.DWORD]
        k32.GetConsoleProcessList.restype = wintypes.DWORD
        u32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        u32.ShowWindow.restype = wintypes.BOOL
        hwnd_console = k32.GetConsoleWindow()
        if not hwnd_console:
            return
        pids = (wintypes.DWORD * 4)()
        count = k32.GetConsoleProcessList(pids, 4)
        if count == 1:
            u32.ShowWindow(hwnd_console, 0)
    except Exception:
        pass


def _extract_python_script_arg(cmdline):
    """提取 python 实际运行的脚本路径，排除 -m 模块模式（避免误杀 flake8/py_compile 等工具）"""
    skip_next = False
    for arg in cmdline[1:]:
        s = str(arg).strip().strip('"')
        if not s:
            continue
        if skip_next:
            skip_next = False
            continue
        if s in ("-m", "-c"):
            return None
        if s in ("-W", "-X", "-Q"):
            skip_next = True
            continue
        if s.startswith("-"):
            continue
        return s
    return None


def is_target_bot_process(proc):
    try:
        name = (proc.name() or "").lower()
        if "python" not in name and "wechat_ai_bot" not in name:
            return False
        cmdline = proc.cmdline() or []
        cmd_str = " ".join(str(c) for c in cmdline).lower()
        try:
            exe_str = (proc.exe() or "").lower()
        except Exception:
            exe_str = ""

        # 1. 严格排除所有形态的 GUI 控制中心 (仅匹配进程名与脚本文件名，避免误伤安装目录名)
        gui_keywords = [
            "gui", "控制中心", "wechat_bot_gui",
            "微信ai自动回复", "微信ai回复(开发版)", "微信ai回复（开发版）", "微信ai回复-开发版"
        ]
        exe_base = os.path.basename(exe_str) if exe_str else ""
        arg_bases = [
            os.path.basename(str(c).strip().strip('"')).lower()
            for c in cmdline
            if c is not None
        ]
        target_names = [name, exe_base, *arg_bases]
        if any(k in t for t in target_names if t for k in gui_keywords):
            return False

        # 2. 严格排除稳定版与其它无关进程
        if "稳定版" in cmd_str or "稳定版" in exe_str or "wechat_ai_bot_stable" in cmd_str:
            return False

        ws_norm = os.path.normcase(os.path.abspath(BASE_DIR))

        # 3. 精准命中当前目录的开发版后台守护核心 (源码模式与打包模式，严格目录全等防多目录串杀)
        if "python" in name:
            script_arg = _extract_python_script_arg(cmdline)
            if not script_arg or os.path.basename(script_arg).lower() != "wechat_ai_bot_dev.py":
                return False
            if os.path.isabs(script_arg):
                arg_dir = os.path.normcase(os.path.dirname(os.path.abspath(script_arg)))
                return arg_dir == ws_norm
            try:
                cwd_norm = os.path.abspath(proc.cwd())
                resolved = os.path.normcase(os.path.dirname(os.path.abspath(os.path.join(cwd_norm, script_arg))))
                return resolved == ws_norm
            except Exception:
                return False

        if "wechat_ai_bot" in name:
            if exe_str:
                exe_dir = os.path.normcase(os.path.dirname(os.path.abspath(exe_str)))
                return exe_dir == ws_norm
            return False
    except Exception:
        pass
    return False


def _stop_proc_gracefully(proc):
    """优先温和 terminate（降低打断 Win32 按键注入卡住 Ctrl 的风险），超时后再 kill"""
    try:
        proc.terminate()
    except psutil.NoSuchProcess:
        return True
    except Exception:
        return False
    try:
        proc.wait(timeout=0.8)
        return True
    except psutil.TimeoutExpired:
        try:
            proc.kill()
            proc.wait(timeout=1.0)
            return True
        except psutil.NoSuchProcess:
            return True
        except Exception:
            return False
    except Exception:
        return False


def kill_wechat_bot():
    my_pid = os.getpid()
    still_alive = False

    # 1. Kill by PID file
    if os.path.exists(PID_FILE):
        pid_removed_ok = True
        try:
            with open(PID_FILE, "r", encoding="utf-8") as f:
                pid_str = f.read().strip()
            if pid_str:
                pid = int(pid_str)
                if pid != my_pid and psutil.pid_exists(pid):
                    p = psutil.Process(pid)
                    if is_target_bot_process(p):
                        if _stop_proc_gracefully(p):
                            print(f"Terminated WeChat Bot Dev by PID {pid}")
                        else:
                            pid_removed_ok = False
                            still_alive = True
        except Exception:
            pass
        if pid_removed_ok:
            try:
                os.remove(PID_FILE)
            except Exception:
                pass

    # 2. Iterate processes and kill only current-directory dev bot processes
    for p in psutil.process_iter():
        try:
            if p.pid == my_pid:
                continue
            if is_target_bot_process(p):
                if _stop_proc_gracefully(p):
                    print(f"Terminated WeChat Bot Dev PID: {p.pid}")
                else:
                    still_alive = True
        except Exception:
            pass

    return not still_alive


if __name__ == "__main__":
    _hide_standalone_console()
    kill_wechat_bot()
