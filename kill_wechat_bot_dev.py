import os
import psutil
import ctypes

# Windows Win32 Console Auto-Hide
try:
    hwnd_console = ctypes.windll.kernel32.GetConsoleWindow()
    if hwnd_console:
        ctypes.windll.user32.ShowWindow(hwnd_console, 0)
except Exception:
    pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PID_FILE = os.path.join(BASE_DIR, "wechat_bot_dev.pid")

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

        # 1. 严格排除所有形态的 GUI 控制中心 (GUI 绝对豁免，优先判定)
        gui_keywords = [
            "gui", "控制中心", "wechat_bot_gui",
            "微信ai自动回复", "微信ai回复(开发版)", "微信ai回复（开发版）", "微信ai回复-开发版"
        ]
        if any(k in name or k in cmd_str or k in exe_str for k in gui_keywords):
            return False

        # 2. 严格排除稳定版与其它无关进程
        if "稳定版" in cmd_str or "稳定版" in exe_str or "wechat_ai_bot_stable" in cmd_str:
            return False

        ws_norm = os.path.normcase(os.path.abspath(BASE_DIR))
        ws_is_closed = "闭源" in ws_norm

        # 3. 精准命中当前目录的开发版后台守护核心 (源码模式与打包模式，防止多目录串杀)
        if "wechat_ai_bot_dev.py" in cmd_str:
            matched_script_arg = False
            for arg in cmdline[1:]:
                arg_s = str(arg).strip().strip('"')
                if arg_s.lower().endswith("wechat_ai_bot_dev.py"):
                    matched_script_arg = True
                    if os.path.isabs(arg_s):
                        arg_dir = os.path.normcase(os.path.dirname(os.path.abspath(arg_s)))
                        return arg_dir == ws_norm
            try:
                cwd_norm = os.path.normcase(os.path.abspath(proc.cwd()))
                return cwd_norm == ws_norm
            except Exception:
                if matched_script_arg:
                    return ws_is_closed == ("闭源" in cmd_str or "闭源" in exe_str)
                return False

        if "wechat_ai_bot" in name:
            if exe_str:
                exe_dir = os.path.normcase(os.path.dirname(os.path.abspath(exe_str)))
                return exe_dir == ws_norm
            return ws_norm in cmd_str
    except Exception:
        pass
    return False

def kill_wechat_bot():
    my_pid = os.getpid()
    killed_procs = []

    # 1. Kill by PID file
    if os.path.exists(PID_FILE):
        try:
            with open(PID_FILE, "r", encoding="utf-8") as f:
                pid_str = f.read().strip()
            if pid_str:
                pid = int(pid_str)
                if pid != my_pid and psutil.pid_exists(pid):
                    p = psutil.Process(pid)
                    if is_target_bot_process(p):
                        p.kill()
                        killed_procs.append(p)
                        print(f"Terminated WeChat Bot Dev by PID {pid}")
        except Exception:
            pass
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
                p.kill()
                killed_procs.append(p)
                print(f"Terminated WeChat Bot Dev PID: {p.pid}")
        except Exception:
            pass

    if killed_procs:
        psutil.wait_procs(killed_procs, timeout=1.5)

if __name__ == "__main__":
    kill_wechat_bot()
