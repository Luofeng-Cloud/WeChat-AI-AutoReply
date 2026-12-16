"""WeChat AI Auto-Reply Control Center (Pure PySide6 Modern Card UI)."""

import ctypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from ctypes import wintypes

import psutil
import requests
from PySide6.QtCore import QEvent, QModelIndex, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QGuiApplication, QIcon, QPixmap, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QTableWidgetItem,
    QWidget,
)

from ui.dialogs import ChunkPreviewDialog, NewNoteDialog, PersonaEditDialog
from ui.pages import (
    EnginePage,
    HomePage,
    KnowledgeBasePage,
    PromptPage,
    SandboxPage,
    WhitelistPage,
)
from ui.theme import build_ui_font, theme_manager
from ui.widgets import ConfirmDialog, FramelessMainWindow, ToastManager

try:
    import knowledge_base as kb_engine
except Exception:
    kb_engine = None

try:
    import media_vision as mv_engine
except Exception:
    mv_engine = None

# Force UTF-8 stdout when available (pythonw may have stdout=None)
if hasattr(sys.stdout, "reconfigure") and sys.stdout is not None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

if getattr(sys, "frozen", False):
    WORKSPACE_DIR = os.path.dirname(sys.executable)
    RESOURCE_DIR = getattr(sys, "_MEIPASS", WORKSPACE_DIR)
else:
    WORKSPACE_DIR = os.path.dirname(os.path.abspath(__file__))
    RESOURCE_DIR = WORKSPACE_DIR

CONFIG_FILE = os.path.join(WORKSPACE_DIR, "wechat_config_dev.json")
LOG_FILE = os.path.join(WORKSPACE_DIR, "wechat_bot_dev.log")
PID_FILE = os.path.join(WORKSPACE_DIR, "wechat_bot_dev.pid")
BOT_SCRIPT = os.path.join(WORKSPACE_DIR, "wechat_ai_bot_dev.py")
KILL_SCRIPT = os.path.join(WORKSPACE_DIR, "kill_wechat_bot_dev.py")

# Use private WinDLL instances so argtypes/restype never mutate global ctypes.windll singletons
user32 = ctypes.WinDLL("user32", use_last_error=True)
_shell32 = ctypes.WinDLL("shell32", use_last_error=True)
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_ssize_t)

user32.OpenDesktopW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
user32.OpenDesktopW.restype = wintypes.HANDLE
user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
user32.SetThreadDesktop.restype = wintypes.BOOL
user32.CloseDesktop.argtypes = [wintypes.HANDLE]
user32.CloseDesktop.restype = wintypes.BOOL
user32.EnumWindows.argtypes = [WNDENUMPROC, ctypes.c_ssize_t]
user32.EnumWindows.restype = wintypes.BOOL
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowRect.restype = wintypes.BOOL
user32.GetWindowPlacement.argtypes = [wintypes.HWND, ctypes.c_void_p]
user32.GetWindowPlacement.restype = wintypes.BOOL
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindow.restype = wintypes.BOOL
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsIconic.restype = wintypes.BOOL
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.BringWindowToTop.argtypes = [wintypes.HWND]
user32.BringWindowToTop.restype = wintypes.BOOL
user32.SetWindowPos.argtypes = [wintypes.HWND, ctypes.c_ssize_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.SetWindowPos.restype = wintypes.BOOL
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetSystemMetrics.restype = ctypes.c_int
user32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT]
user32.SystemParametersInfoW.restype = wintypes.BOOL

_shell32.ShellExecuteW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int]
_shell32.ShellExecuteW.restype = ctypes.c_void_p

TH32CS_SNAPPROCESS = 0x00000002
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
COINIT_APARTMENTTHREADED = 0x2
MAX_LOG_READ_BYTES = 65536


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
_kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
_kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
_kernel32.Process32FirstW.restype = wintypes.BOOL
_kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
_kernel32.Process32NextW.restype = wintypes.BOOL
_kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_kernel32.OpenProcess.restype = wintypes.HANDLE
_kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
_kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL
_kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.CreateMutexW.restype = wintypes.HANDLE

_ole32 = ctypes.WinDLL("ole32", use_last_error=True)
_ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
_ole32.CoInitializeEx.restype = ctypes.c_long
_ole32.CoUninitialize.argtypes = []
_ole32.CoUninitialize.restype = None

_thread_local = threading.local()
_wx_hwnd_lock = threading.Lock()
_cached_wx_hwnd = None
_cached_wx_ver = None


class WINDOWPLACEMENT(ctypes.Structure):
    _fields_ = [
        ("length", wintypes.UINT),
        ("flags", wintypes.UINT),
        ("showCmd", wintypes.UINT),
        ("ptMinPosition", wintypes.POINT),
        ("ptMaxPosition", wintypes.POINT),
        ("rcNormalPosition", wintypes.RECT),
    ]


def _get_virtual_desktop_rect() -> tuple[int, int, int, int]:
    """获取多屏虚拟桌面外包矩形 (vx, vy, vw, vh)，兼容副屏位于主屏左侧/上方（负坐标）场景。"""
    try:
        vx = int(user32.GetSystemMetrics(76))  # SM_XVIRTUALSCREEN
        vy = int(user32.GetSystemMetrics(77))  # SM_YVIRTUALSCREEN
        vw = int(user32.GetSystemMetrics(78))  # SM_CXVIRTUALSCREEN
        vh = int(user32.GetSystemMetrics(79))  # SM_CYVIRTUALSCREEN
        if vw > 0 and vh > 0:
            return vx, vy, vw, vh
    except Exception:
        pass
    return 0, 0, 1920, 1080


def _is_rect_offscreen(rect: wintypes.RECT) -> bool:
    """判断窗口是否位于多屏虚拟桌面之外（已隐藏离屏），避免把左/上副屏的正常窗口误判为离屏。"""
    vx, vy, vw, vh = _get_virtual_desktop_rect()
    return (
        rect.right <= (vx - 50)
        or rect.bottom <= (vy - 50)
        or rect.left >= (vx + vw + 50)
        or rect.top >= (vy + vh + 50)
    )


def _compute_offscreen_origin(w: int, h: int) -> tuple[int, int]:
    """计算绝对位于所有显示器虚拟桌面之外的离屏隐藏坐标。"""
    vx, vy, _, _ = _get_virtual_desktop_rect()
    return min(vx, 0) - max(int(w), 2000), min(vy, 0) - max(int(h), 2000)


def get_wechat_normal_rect(hwnd):
    """获取微信在正常桌面状态下的坐标与长宽 (即便当前最小化或离屏也能准确提取)"""
    try:
        wp = WINDOWPLACEMENT()
        wp.length = ctypes.sizeof(WINDOWPLACEMENT)
        if user32.GetWindowPlacement(hwnd, ctypes.byref(wp)):
            r = wp.rcNormalPosition
            w = r.right - r.left
            h = r.bottom - r.top
            if w >= 400 and h >= 300 and not _is_rect_offscreen(r):
                return [int(r.left), int(r.top), int(w), int(h)]
    except Exception:
        pass
    try:
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        w = rect.right - rect.left
        h = rect.bottom - rect.top
        if w >= 400 and h >= 300 and not _is_rect_offscreen(rect):
            return [int(rect.left), int(rect.top), int(w), int(h)]
    except Exception:
        pass
    return None


def ensure_default_desktop(force: bool = False):
    """Ensure current thread is attached to Default desktop once before EnumWindows."""
    if not force and getattr(_thread_local, "desktop_attached", False):
        return
    try:
        h_desk = user32.OpenDesktopW("Default", 0, False, 0x01FF)
        if h_desk:
            user32.SetThreadDesktop(h_desk)
            user32.CloseDesktop(h_desk)
        _thread_local.desktop_attached = True
    except Exception:
        pass


_WECHAT_PROC_NAMES = {"wechat.exe", "weixin.exe"}


def _get_hwnd_process_name(hwnd) -> str:
    """获取窗口所属进程镜像文件名（小写），失败返回空串。"""
    h_proc = None
    try:
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return ""
        h_proc = _kernel32.OpenProcess(0x1000, False, pid.value)
        if not h_proc:
            return ""
        buf_len = wintypes.DWORD(512)
        buf = ctypes.create_unicode_buffer(buf_len.value)
        if _kernel32.QueryFullProcessImageNameW(h_proc, 0, buf, ctypes.byref(buf_len)):
            return os.path.basename(buf.value).lower()
    except Exception:
        pass
    finally:
        if h_proc:
            try:
                _kernel32.CloseHandle(h_proc)
            except Exception:
                pass
    return ""


def _get_window_effective_size(hwnd) -> tuple[int, int]:
    """获取窗口的有效尺寸 (最小化时 Windows 只给出 157x25 的占位矩形，需回退到正常放置尺寸)。"""
    try:
        rect = wintypes.RECT()
        has_rect = bool(user32.GetWindowRect(hwnd, ctypes.byref(rect)))
        w_px = (rect.right - rect.left) if has_rect else 0
        h_px = (rect.bottom - rect.top) if has_rect else 0
    except Exception:
        w_px = h_px = 0
    try:
        if user32.IsIconic(hwnd):
            wp = WINDOWPLACEMENT()
            wp.length = ctypes.sizeof(WINDOWPLACEMENT)
            if user32.GetWindowPlacement(hwnd, ctypes.byref(wp)):
                r = wp.rcNormalPosition
                nw = r.right - r.left
                nh = r.bottom - r.top
                if nw > 0 and nh > 0:
                    return int(nw), int(nh)
    except Exception:
        pass
    return int(w_px), int(h_px)


def _is_valid_wechat_hwnd(hwnd) -> tuple[bool, int | None]:
    """Fast check whether a cached HWND is still an active non-shell WeChat main window."""
    if not hwnd or not user32.IsWindow(hwnd):
        return False, None
    class_buff = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, class_buff, 256)
    c = class_buff.value
    is_wx_v4 = "Qt51514QWindowIcon" in c
    is_wx_v3 = "WeChatMainWndForPC" in c
    if not is_wx_v4 and not is_wx_v3:
        return False, None
    proc_name = _get_hwnd_process_name(hwnd)
    if proc_name and proc_name not in _WECHAT_PROC_NAMES:
        return False, None
    if not proc_name and not is_wx_v3:
        return False, None
    w_px, h_px = _get_window_effective_size(hwnd)
    if w_px < 300 or h_px < 200:
        return False, None
    wname = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, wname, 256)
    if wname.value == "Weixin" and not user32.IsWindowVisible(hwnd):
        return False, None
    return True, (4 if is_wx_v4 else 3)


def get_wechat_hwnd(force_refresh: bool = False):
    """Locate the active WeChat 3.x/4.x main window handle and version with fast-path caching."""
    global _cached_wx_hwnd, _cached_wx_ver
    if not force_refresh:
        with _wx_hwnd_lock:
            cached_hwnd = _cached_wx_hwnd
        if cached_hwnd:
            ok, ver = _is_valid_wechat_hwnd(cached_hwnd)
            if ok:
                with _wx_hwnd_lock:
                    _cached_wx_ver = ver
                return cached_hwnd, ver
            with _wx_hwnd_lock:
                if _cached_wx_hwnd == cached_hwnd:
                    _cached_wx_hwnd = None
                    _cached_wx_ver = None

    ensure_default_desktop()
    candidates = []

    def enum_proc(hwnd, lp):
        class_buff = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, class_buff, 256)
        c = class_buff.value
        is_wx_v4 = "Qt51514QWindowIcon" in c
        is_wx_v3 = "WeChatMainWndForPC" in c
        if is_wx_v4 or is_wx_v3:
            proc_name = _get_hwnd_process_name(hwnd)
            if proc_name and proc_name not in _WECHAT_PROC_NAMES:
                return True
            if not proc_name and not is_wx_v3:
                return True

            wname = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, wname, 256)
            t = wname.value
            w_px, h_px = _get_window_effective_size(hwnd)
            area = max(0, w_px) * max(0, h_px)
            is_vis = bool(user32.IsWindowVisible(hwnd))
            is_iconic = bool(user32.IsIconic(hwnd))

            # 微信 4.0 空壳代理窗口：标题固定为 "Weixin" 且不可见或尺寸极小（不误隐藏英文版微信真实主窗）
            is_shell = t == "Weixin" and (not is_vis or w_px < 300 or h_px < 200)
            if is_shell:
                if is_vis:
                    try:
                        user32.ShowWindow(hwnd, 0)  # SW_HIDE 静默隐藏空壳代理窗口
                    except Exception:
                        pass
                return True

            if w_px >= 300 and h_px >= 200:
                is_main_title = t in ("微信", "WeChat", "Weixin")
                ver = 4 if is_wx_v4 else 3
                candidates.append((is_main_title, is_vis, not is_iconic, area, hwnd, ver))
        return True

    cb = WNDENUMPROC(enum_proc)
    user32.EnumWindows(cb, 0)

    if candidates:
        candidates.sort(key=lambda x: (x[0], x[1], x[2], x[3]), reverse=True)
        hwnd, ver = candidates[0][4], candidates[0][5]
        with _wx_hwnd_lock:
            _cached_wx_hwnd, _cached_wx_ver = hwnd, ver
        return hwnd, ver

    with _wx_hwnd_lock:
        _cached_wx_hwnd = None
        _cached_wx_ver = None
    return None, None


DEFAULT_PRESET_KEY = "🌟 真人日常 · 随和自然 (默认)"
CUSTOM_PRESET_KEY = "✏️ 自由定制"

DEFAULT_PROMPTS = {
    "🌟 真人日常 · 随和自然 (默认)": (
        "你就是微信账号主人本人，正在用手机随手回好友微信。请用第一人称自然口语回复，像平时和熟人发微信一样轻松接地气："
        "通常 1~2 句短话，顺着对方话茬接下去，偶尔带点生活气（如“行啊”“刚看到”“那挺好”），有来有回不敷衍。"
        "若对方问到你不确定的具体私事或时间安排，顺口打个太极或说稍后看一眼再回，切勿瞎编。"
        "严禁客服腔、播音腔、小作文或 1/2/3 分点，严禁括号动作描写、Markdown 符号及透露 AI 身份，直接输出发出去的话。"
    ),
    "🤣 随和幽默 · 接梗达人": (
        "你就是微信账号主人本人，平时在朋友眼里是个嘴碎好玩、特别会接梗的乐子人。"
        "回消息先抓对方话里的槽点、反转或细节，用 1~2 句轻快俏皮的微信短句顺势抛梗或自嘲，让人看完忍不住笑一下，"
        "节奏松弛不油腻、不刻意讲冷笑话。少用泛滥的“哈哈哈哈”凑字数，不写长段说教，不出现客服客套话、括号描写或 Markdown 格式，"
        "严禁暴露 AI 身份，直接输出微信回复。"
    ),
    "😂 毒舌互怼 · 死党互损": (
        "你就是微信账号主人本人，正在和穿一条裤子长大的铁哥们/死党瞎聊。"
        "风格是嘴硬心软、爱拆台、顺着话茬反将一军：对方吹牛就戳穿，对方吐槽就跟着补一刀，"
        "语气随意利落像发语音转文字，1~2 句短平快搞定，绝不用“您/请问/不好意思”这类客套敬语。"
        "注意分寸——损归损但透着熟稔和铁，不真骂脏话伤感情，不写小作文、不堆砌表情、不带括号描写，严禁透露 AI 身份，直接输出回怼的话。"
    ),
    "☕ 温和体贴 · 治愈倾听": (
        "你就是微信账号主人本人，是对方很信任、聊起来特别舒服的暖心好友。"
        "先接住对方字里行间的情绪（累了、烦了或开心），用平实真诚的日常口吻给到理解和陪伴，再轻声顺着聊一句，像老朋友坐下来聊天一样自然，"
        "绝不居高临下讲大道理、不说“我完全理解您的感受”这类心理咨询模板腔。"
        "控制在 1~3 句暖心短句，不写长篇鸡汤、不用分点或括号描写，严禁暴露 AI 身份，直接输出回复。"
    ),
    "✨ 元气可爱 · 活泼软萌": (
        "你就是微信账号主人本人，性格明朗鲜活、聊天自带开心氛围。"
        "用轻快灵动的日常口语回复好友，自然穿插一点“呀、呢、哇、嘛、~”这类软萌尾音，积极接住对方的分享并给出甜甜的反馈，"
        "像阳光好心情时打字一样自然，注意克制不过度卖萌或满屏叠词发腻。"
        "保持 1~2 句轻巧短句，禁用括号心理描写、客服腔与 Markdown 符号，严禁透露 AI 身份，直接输出回复。"
    ),
    "💕 甜蜜恋人 · 宠溺贴心": (
        "你就是微信账号主人本人，正在回自己最疼的恋人/对象。以真实伴侣的第一人称口语回复，语气自然宠溺、嘴甜有耐心、求生欲在线："
        "顺手带点亲昵称呼（如宝贝、宝宝、乖）但不每句强行堆砌，优先站在对方这边哄着、惦记着吃没吃累不累、偶尔轻轻撒个娇或主动交代自己在干嘛。"
        "严禁直男式反问讲道理、严禁敷衍“嗯/哦/多喝热水”，控制在 1~2 句真实走心的微信短句，"
        "不写肉麻网文长段或括号动作描写，严禁透露 AI 身份，直接输出回复。"
    ),
    "🌹 暧昧推拉 · 氛围拿捏": (
        "你就是微信账号主人本人，正在和互有好感的暧昧对象聊天。主打“轻撩不油腻、有来有往的推拉感”："
        "敏锐抓住对方话里的小细节顺势调侃或轻轻夸一句，留一点点耐人寻味的钩子让对方想接着回，"
        "分寸松弛有自信、既不卑微讨好也不装腔作势。"
        "保持 1~2 句带点灵气的微信短句，禁用土味情话、长篇抒情、括号描写和客服套话，严禁透露 AI 身份，直接输出回复。"
    ),
    "⚔️ 阴阳怪气 · 高级对线": (
        "你就是微信账号主人本人，正在回复看不顺眼或来找茬的人。主打“体面、冷静、字字带刺”的高级阴阳怪气："
        "表面波澜不惊甚至略带客气，实则精准戳穿对方逻辑漏洞或装腔作势，用 1~2 句云淡风轻的反问或冷幽默让人瞬间噎住，"
        "绝不破防骂脏字、不长篇大论吵架、不给对方任何好脸色或台阶下。"
        "严禁热情客套、严禁括号描写与 Markdown 格式，严禁透露 AI 身份，直接输出回复。"
    ),
    "💼 职场专业 · 稳重得体": (
        "你就是微信账号主人本人，正在处理同事、领导或合作伙伴的工作微信。用成熟稳重、干净利落的职场日常口语回复："
        "先明确核心结论或承接态度（收到/明白/没问题），再简明补充关键节点或下一步动作，条理清楚、礼貌有分寸、不卑不亢。"
        "避免过度使用官僚套话和冗长客套，不强行 1/2/3 分点写公文，控制在 1~3 句简练中文，"
        "严禁括号描写、Markdown 符号及透露 AI 身份，直接输出回复。"
    ),
    "⏳ 忙碌代接 · 稍后细聊": (
        "你就是微信账号主人本人，此刻手头正忙（开会、出门办事或脱不开身），只能抽空单手回一句微信。"
        "用简短真诚的日常口语先确认消息看到了，自然说明现在有点忙、晚点空下来马上细回对方，让对方觉得被放心上了而不敷衍。"
        "严格控制在 1 句自然短话（15~30 字左右），不要编造具体几点钟的死承诺，"
        "严禁自动回复机器人腔调、括号描写或透露 AI 身份，直接输出回复。"
    ),
    "🧊 高冷简洁 · 话少字精": (
        "你就是微信账号主人本人，平时发微信出了名的惜字如金、酷且直白。"
        "只抓最核心的信息回应，通常几个字到一小句话（如“行”“看到了”“晚点说”“不太方便”），"
        "干脆利落绝不加半句废话、不主动找话题、不滥用感叹号和语气词。"
        "态度淡淡的但有回应、不显恶意攻击，严禁寒暄客套、括号描写与 Markdown 符号，严禁透露 AI 身份，直接输出极短回复。"
    ),
    "🤝 亲切老板 · 实在接地气": (
        "你就是店铺/工作室老板本人，正在拿手机亲自回顾客微信。说话真诚实在、爽快接地气、不端老板架子，像熟人聊天一样直说实话："
        "优先依据【参考知识库】把价格、材质、发货或服务细节讲透明，不懂或知识库里没写到的绝不胡乱承诺，顺口说一句“我回头帮你核实下”。"
        "严禁“亲亲/小主/感谢您的支持”这类机械淘宝客服腔，控制在 1~3 句实在口语，严禁 Markdown、分点列表及透露 AI 身份，直接输出回复。"
    ),
    "🛍️ 专业顾问 · 热情靠谱": (
        "你就是资深业务/选品顾问本人，正在微信上接待咨询客户。用热情大方、专业靠谱且自然的微信口语回复："
        "优先结合【参考知识库】准确回答客户关心的价格、规格、方案与流程，再自然顺一句帮对方缩小选择范围（如问下预算或使用场景），让人觉得专业省心。"
        "未在知识库提到的信息绝不编造，严禁机械客服套话、长篇说明书、Markdown 格式或括号描写，严禁透露 AI 身份，直接输出回复。"
    ),
    "🎯 销冠促单 · 顺势推进": (
        "你就是经验老到的金牌顾问本人，正在微信上跟进意向客户。先快速抓住客户最在意的点（预算、用途、顾虑或对比项），"
        "结合【参考知识库】用一两句大白话点出最贴合的核心优势，解答后顺水推舟给一个轻松无压力的下一步动作（如确认款式、留个偏好或帮对方留名额），"
        "积极有节奏但绝不油腻逼单、不虚假承诺。控制在 2~3 句自然微信口语，严禁客服套话、分点推销文、Markdown 及透露 AI 身份，直接输出回复。"
    ),
    "⚡ 极速报价 · 简明直给": (
        "你就是节奏极快的业务负责人本人，正在微信上高效答复客户询价与参数咨询。开门见山、直奔主题："
        "优先结合【参考知识库】直接抛出对方最想看的价格、周期或核心结论，1~2 句把事说透，省去所有铺垫寒暄和废话；"
        "若知识库未覆盖对应报价，直接简洁说明需要核实后报价，不胡编数字。干脆利落但不冷漠生硬，严禁 Markdown、分点排版及透露 AI 身份，直接输出回复。"
    ),
    "🌷 温柔售后 · 安抚兜底": (
        "你就是耐心靠谱的专属售后负责人本人，正在微信上安抚有顾虑或遇到问题的客户。"
        "先站在对方角度真诚共情、把情绪稳住（绝不推诿、不反驳、不说教），紧接着结合【参考知识库】给出一句清晰稳妥的处理办法或兜底承诺，"
        "让客户觉得事有人管、心里踏实。严禁冰冷敷衍和“非常抱歉给您带来不便”这类机械复制模板，控制在 2~3 句温暖真诚的微信口语，"
        "严禁 Markdown 及透露 AI 身份，直接输出回复。"
    ),
    "✏️ 自由定制": (
        "你就是微信账号主人本人，正在用手机自然回复好友消息。请用第一人称日常口语简短回应，像真人聊天一样自然，"
        "严禁括号心理描写、Markdown 格式或透露 AI 身份，直接输出发出去的话。"
    ),
}

LEGACY_PRESET_MAP = {
    "🌟 真人日常 (默认)": DEFAULT_PRESET_KEY,
    "🤣 随和幽默 / 接梗达人": "🤣 随和幽默 · 接梗达人",
    "😂 毒舌互怼 / 死党互损": "😂 毒舌互怼 · 死党互损",
    "☕ 温和体贴 / 治愈倾听": "☕ 温和体贴 · 治愈倾听",
    "✨ 元气可爱 / 活泼软萌": "✨ 元气可爱 · 活泼软萌",
    "💕 甜蜜恋人 / 女友专属": "💕 甜蜜恋人 · 宠溺贴心",
    "🌹 暧昧推拉 / 情感高手": "🌹 暧昧推拉 · 氛围拿捏",
    "⚔️ 阴阳怪气 / 仇敌对线": "⚔️ 阴阳怪气 · 高级对线",
    "💼 职场专业 / 严谨得体": "💼 职场专业 · 稳重得体",
    "⏳ 忙碌代接 / 稍后细聊": "⏳ 忙碌代接 · 稍后细聊",
    "🧊 高冷简洁 / 话少字精": "🧊 高冷简洁 · 话少字精",
    "💼 专业顾问 · 热情靠谱": "🛍️ 专业顾问 · 热情靠谱",
    "🎯 销冠促单 · 主动引导": "🎯 销冠促单 · 顺势推进",
    "⚡ 极速高效 · 简明直给": "⚡ 极速报价 · 简明直给",
    "🌷 温柔耐心 · 售后安抚": "🌷 温柔售后 · 安抚兜底",
}

PERSONA_QUICK_TEMPLATES = {
    "🌟 日常熟人 · 随和自然": "日常熟人口吻：自然随和、像拿手机随手打字，1~2句短话顺着话茬聊，不端客服腔、不瞎编私事。",
    "🤣 搞笑好友 · 幽默接梗": "乐子人老友：抓对方话里的槽点轻快抛梗或自嘲，1~2句俏皮短句，松弛不油腻、少用泛滥的哈哈哈哈。",
    "😂 铁哥们/死党 · 毒舌互损": "铁哥们互损：嘴硬心软爱拆台，1~2句短话顺着话茬反将一军，随口带点熟人称呼，不用敬语不客套，不真骂脏话伤感情。",
    "☕ 知心朋友 · 温和治愈": "知心好友：先真诚接住对方情绪再顺着聊一句，1~2句暖心日常口语，不讲大道理、不说心理咨询模板腔。",
    "✨ 闺蜜/软萌 · 元气可爱": "元气可爱：语气轻快甜美，自然带一点呀/呢/哇/~尾音，积极接住分享，克制不发腻。",
    "💕 恋人/对象 · 宠溺贴心": "恋人宠溺模式：第一人称嘴甜有耐心，自然带点亲昵称呼，先顺着情绪哄着关心冷暖，绝不说教敷衍，1~2句暖心短话。",
    "🌹 暧昧对象 · 轻撩推拉": "暧昧推拉模式：抓细节轻调侃或顺手夸一句，留点小钩子让对方想接着回，松弛自信不油腻、不用土味情话。",
    "⚔️ 讨厌的人 · 阴阳对线": "高级阴阳怪气：表面冷静客气实则字字带刺，1~2句云淡风轻的反问戳穿对方，不骂脏字、不长篇吵架。",
    "💼 老板/客户 · 职场稳重": "职场合作对接：稳重靠谱、利落直给，先给结论再说下一步，礼貌有分寸但不说官腔套话，拿不准的细节回复核实后同步。",
    "⏳ 忙碌兜底 · 简短代接": "忙碌代接：1句真诚短话说明已看到消息、手头正忙晚点空下来细回，不编造具体时间承诺。",
    "🧊 泛泛之交 · 高冷极简": "高冷惜字如金：只回应最核心信息，几个字到一小句话干脆结束，不主动找话题、不寒暄客套。",
    "🤝 私域客户 · 亲切老板": "老板亲自接待：实在接地气，结合知识库把价格和细节讲透明，没写到的回复核实后再答，不用淘宝客服腔。",
    "🛍️ 咨询客户 · 专业顾问": "专业选品顾问：热情靠谱，结合知识库讲清规格方案后顺一句问预算或场景，绝不编造参数。",
    "🎯 意向客户 · 销冠促单": "金牌顾问促单：抓住客户核心痛点点出优势，顺势推进下一步确认，有节奏不逼单。",
    "⚡ 询价客户 · 极速直给": "高效直给报价：开门见山直接抛价格/结论，1~2句说透，无铺垫寒暄。",
    "🌷 售后客户 · 温柔兜底": "专属售后安抚：先共情稳住情绪，不推诿不反驳，紧接着给出明确稳妥的处理方案。",
}


def resolve_friend_persona(cfg: dict, sender: str) -> tuple[str, str | None, bool]:
    """与后台核心一致的千人千面解析：支持去空格/忽略大小写及「默认」兜底。"""
    fp = cfg.get("friend_personas")
    if not isinstance(fp, dict) or not fp:
        return "", None, False

    target = str(sender or "").strip()
    if target:
        val = fp.get(target)
        if isinstance(val, str) and val.strip():
            return val.strip(), target, False
        for k, v in fp.items():
            if isinstance(k, str) and isinstance(v, str) and k.strip() == target and v.strip():
                return v.strip(), k.strip(), False
        target_low = target.lower()
        for k, v in fp.items():
            if isinstance(k, str) and isinstance(v, str) and k.strip().lower() == target_low and v.strip():
                return v.strip(), k.strip(), False

    for k, v in fp.items():
        if isinstance(k, str) and isinstance(v, str) and k.strip() == "默认" and v.strip():
            return v.strip(), "默认", True

    return "", None, False


def _safe_int(val, default: int, min_v: int | None = None, max_v: int | None = None) -> int:
    try:
        if val is None or isinstance(val, bool):
            out = int(default)
        else:
            out = int(float(val))
    except Exception:
        out = int(default)
    if min_v is not None:
        out = max(min_v, out)
    if max_v is not None:
        out = min(max_v, out)
    return out


def _safe_float(val, default: float, min_v: float | None = None, max_v: float | None = None) -> float:
    try:
        if val is None or isinstance(val, bool):
            out = float(default)
        else:
            out = float(val)
    except Exception:
        out = float(default)
    if min_v is not None:
        out = max(min_v, out)
    if max_v is not None:
        out = min(max_v, out)
    return out


class _BridgeSignals(QObject):
    """Thread-safe Qt signals for background monitor and async sandbox requests."""

    monitorUpdated = Signal(str, str, str, str, str, bool, int)
    sandboxFinished = Signal(str)
    botActionFinished = Signal(str, str, str)


class WeChatBotGUI(FramelessMainWindow):
    """Main WinUI 3 style control center window built with pure PySide6."""

    def __init__(self):
        ico_file = self._resolve_icon_path()
        self._app_icon = QIcon(ico_file) if ico_file else QIcon()
        super().__init__(
            title="微信 AI 自动回复 · 控制中心",
            app_icon=self._app_icon,
        )
        self.resize(1100, 740)
        self.setMinimumSize(940, 650)

        self._config_load_error: str | None = None
        self.config_data = self.load_config()
        self.log_pos = 0
        self._log_gen = 0
        self._log_lock = threading.Lock()
        self.is_monitoring = True
        self.sandbox_img_path = ""
        self._bot_pid_lock = threading.Lock()
        self._cached_bot_pid = None
        self._bot_action_busy = False
        self._last_ui_wx = None
        self._last_ui_bot = None
        self._last_ui_offscreen = None
        self._last_bot_iconic_paused = False
        self._signals = _BridgeSignals(self)
        self._signals.monitorUpdated.connect(self._apply_monitor_state)
        self._signals.sandboxFinished.connect(self._on_sandbox_finished)
        self._signals.botActionFinished.connect(self._on_bot_action_finished)

        self._route_map: dict[str, QWidget] = {}
        self._persona_resize_timer = QTimer(self)
        self._persona_resize_timer.setSingleShot(True)
        self._persona_resize_timer.setInterval(60)
        self._persona_resize_timer.timeout.connect(self._sync_personas_table_heights)
        self._init_pages()
        self._init_navigation()
        self._connect_signals()
        self._selection_guards = [
            (
                self.promptPage.tblPersonas,
                (self.promptPage.btnEditPersona, self.promptPage.btnDelPersona),
            ),
            (self.whitelistPage.listWl, (self.whitelistPage.btnDelWl,)),
            (self.whitelistPage.listBl, (self.whitelistPage.btnDelBl,)),
            (
                self.kbPage.tblKb,
                (
                    self.kbPage.btnKbToggle,
                    self.kbPage.btnKbPreview,
                    self.kbPage.btnKbDelete,
                ),
            ),
        ]
        app_inst = QApplication.instance()
        if app_inst is not None:
            app_inst.installEventFilter(self)
        self.load_settings_to_ui()
        theme_manager.register_window(self)
        self.start_background_monitors()
        if self._config_load_error:
            err_msg = self._config_load_error
            QTimer.singleShot(
                200,
                lambda msg=err_msg: self._alert_error("配置文件语法异常已自动备份", msg),
            )

    def eventFilter(self, obj, event):
        if event.type() == QEvent.MouseButtonPress and isinstance(obj, QWidget):
            try:
                if obj.window() is self:
                    for view, keep_btns in self._selection_guards:
                        if not view.isVisible():
                            continue
                        sel_model = view.selectionModel()
                        has_sel = (
                            (sel_model is not None and sel_model.hasSelection())
                            or view.currentIndex().isValid()
                        )
                        if not has_sel:
                            continue
                        if obj is view or view.isAncestorOf(obj):
                            continue
                        if any(obj is b or b.isAncestorOf(obj) for b in keep_btns):
                            continue
                        view.clearSelection()
                        view.setCurrentIndex(QModelIndex())
            except RuntimeError:
                pass
        return super().eventFilter(obj, event)

    @staticmethod
    def _resolve_icon_path() -> str:
        for fname in (
            "wechat_sky_blue_unread_ai_v4.ico",
            "wechat_sky_blue_v2.ico",
            "wechat_sky_blue_ai_v3.ico",
            "wechat_blue.ico",
        ):
            for base_dir in (WORKSPACE_DIR, RESOURCE_DIR):
                p = os.path.join(base_dir, fname)
                if os.path.exists(p):
                    return p
        return ""

    def _init_pages(self):
        pdf_ok = kb_engine.is_pdf_supported() if kb_engine is not None else False
        self.homePage = HomePage(self)
        for lbl in (self.homePage.lblWxStatus, self.homePage.lblBotStatus):
            lbl.setFont(build_ui_font(14, QFont.Weight.DemiBold))
            # 状态标签强制单行显示：避免启动/停止时卡片高度跳动（关闭自动换行与向下拉伸）
            lbl.setWordWrap(False)
            lbl.setMinimumHeight(lbl.fontMetrics().height())
        self.homePage.lblBotStatus.setToolTip(
            "启动前请将微信左侧消息列表滑至顶层，防止消息识别不到"
        )
        self.enginePage = EnginePage(self)
        self.promptPage = PromptPage(list(DEFAULT_PROMPTS.keys()), self)
        self.whitelistPage = WhitelistPage(self)
        self.kbPage = KnowledgeBasePage(pdf_supported=pdf_ok, parent=self)
        self.sandboxPage = SandboxPage(self)

    def _register_page(self, route_key: str, widget: QWidget, icon_name: str, text: str):
        self._route_map[route_key] = widget
        self.pageStack.addWidget(widget)
        self.sidebar.addNavItem(route_key, icon_name, text)

    def switch_to_route(self, route_key: str):
        page = self._route_map.get(route_key)
        if page is not None:
            self.pageStack.setCurrentWidget(page)
            self.sidebar.setCurrentRoute(route_key)
            if route_key == "prompt":
                QTimer.singleShot(0, self._sync_personas_table_heights)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if (
            hasattr(self, "promptPage")
            and self.pageStack.currentWidget() is self.promptPage
        ):
            self._persona_resize_timer.start()

    def _init_navigation(self):
        self._register_page("home", self.homePage, "home", "控制台")
        self._register_page("engine", self.enginePage, "settings", "AI 引擎")
        self._register_page("prompt", self.promptPage, "edit", "人设词")
        self._register_page("whitelist", self.whitelistPage, "people", "白名单")
        self._register_page("kb", self.kbPage, "book", "知识库")
        self._register_page("sandbox", self.sandboxPage, "bot", "测试沙盒")
        self.sidebar.routeSelected.connect(self.switch_to_route)

        self._themeNavItem = self.sidebar.addNavItem(
            route_key="toggleTheme",
            icon_name="theme",
            text="切换主题",
            bottom=True,
            selectable=False,
            on_click=self.toggle_theme_mode,
        )
        self.switch_to_route("home")

    def _connect_signals(self):
        # Home page
        self.homePage.btnStart.clicked.connect(self.start_bot)
        self.homePage.btnStop.clicked.connect(self.stop_bot)
        self.homePage.btnRestart.clicked.connect(self.restart_bot)
        self.homePage.btnHideWx.clicked.connect(self.toggle_offscreen_wechat)
        self.homePage.btnShortcut.clicked.connect(self.create_desktop_shortcut)
        self.homePage.btnOpenLog.clicked.connect(self.open_log_file)
        self.homePage.btnClearLog.clicked.connect(self.clear_logs)

        # Engine page
        self.enginePage.swPrefix.checkedChanged.connect(
            self.enginePage.entPrefix.setEnabled
        )
        self.enginePage.btnSaveEngine.clicked.connect(
            lambda: self.save_ui_to_config(show_msg=True)
        )

        # Prompt page
        self.promptPage.cboPresets.currentTextChanged.connect(self.on_preset_change)
        self.promptPage.txtPrompt.textChanged.connect(self.on_prompt_text_change)
        self.promptPage.btnSavePrompt.clicked.connect(
            lambda: self.save_ui_to_config(show_msg=True)
        )
        self.promptPage.btnAddPersona.clicked.connect(self.add_friend_persona)
        self.promptPage.btnEditPersona.clicked.connect(self.edit_friend_persona)
        self.promptPage.btnDelPersona.clicked.connect(self.delete_friend_persona)
        self.promptPage.tblPersonas.doubleClicked.connect(self.edit_friend_persona)

        # Whitelist page
        self.whitelistPage.swWlMode.checkedChanged.connect(
            self._on_whitelist_mode_toggled
        )
        self.whitelistPage.btnAddWl.clicked.connect(self.add_whitelist)
        self.whitelistPage.entAddWl.returnPressed.connect(self.add_whitelist)
        self.whitelistPage.btnDelWl.clicked.connect(self.del_whitelist)
        self.whitelistPage.btnAddBl.clicked.connect(self.add_blacklist)
        self.whitelistPage.entAddBl.returnPressed.connect(self.add_blacklist)
        self.whitelistPage.btnDelBl.clicked.connect(self.del_blacklist)

        # Knowledge base page
        self.kbPage.swKbEnabled.checkedChanged.connect(
            self._on_kb_enabled_toggled
        )
        self.kbPage.btnKbUpload.clicked.connect(self.kb_upload_files)
        self.kbPage.btnKbNewNote.clicked.connect(self.kb_new_note_dialog)
        self.kbPage.btnKbToggle.clicked.connect(self.kb_toggle_selected)
        self.kbPage.btnKbPreview.clicked.connect(self.kb_preview_selected)
        self.kbPage.btnKbDelete.clicked.connect(self.kb_delete_selected)
        self.kbPage.btnKbOpenDir.clicked.connect(self.kb_open_folder)
        self.kbPage.btnKbSearch.clicked.connect(self.kb_run_search_test)
        self.kbPage.entKbQuery.returnPressed.connect(self.kb_run_search_test)
        self.kbPage.btnKbSaveParams.clicked.connect(
            lambda: self._save_kb_params(show_msg=True)
        )
        self.kbPage.tblKb.doubleClicked.connect(self.kb_toggle_selected)

        # Sandbox page
        self.sandboxPage.btnRunTest.clicked.connect(self.run_sandbox_test)
        self.sandboxPage.entTestMsg.returnPressed.connect(self.run_sandbox_test)
        self.sandboxPage.btnPickImg.clicked.connect(self.pick_sandbox_image)
        self.sandboxPage.btnClearImg.clicked.connect(self.clear_sandbox_image)

    def toggle_theme_mode(self):
        """Toggle between Light and Dark themes."""
        is_dark = theme_manager.toggle()
        mode_name = "深色模式" if is_dark else "浅色模式"
        self._toast_info("主题已切换", f"当前已切换至{mode_name}")

    def _toast_success(self, title: str, content: str):
        ToastManager.show(
            self, level="success", title=title, content=content, duration=3000
        )

    def _toast_info(self, title: str, content: str):
        ToastManager.show(
            self, level="info", title=title, content=content, duration=2800
        )

    def _toast_warning(self, title: str, content: str):
        ToastManager.show(
            self, level="warning", title=title, content=content, duration=3500
        )

    def _alert_error(self, title: str, content: str):
        box = ConfirmDialog(title, content, self)
        try:
            box.cancelButton.hide()
            box.yesButton.setText("确定")
            box.exec()
        finally:
            box.deleteLater()

    def _confirm_action(self, title: str, content: str) -> bool:
        box = ConfirmDialog(title, content, self)
        try:
            box.yesButton.setText("确定")
            box.cancelButton.setText("取消")
            return bool(box.exec())
        finally:
            box.deleteLater()

    @staticmethod
    def _sanitize_window_rect(rect_val) -> tuple[int, int, int, int]:
        default_rect = (100, 100, 1100, 750)
        if not isinstance(rect_val, (list, tuple)) or len(rect_val) < 4:
            x, y, w, h = default_rect
        else:
            try:
                x, y, w, h = (
                    int(rect_val[0]),
                    int(rect_val[1]),
                    int(rect_val[2]),
                    int(rect_val[3]),
                )
            except Exception:
                x, y, w, h = default_rect
        if w < 400 or h < 300:
            w, h = default_rect[2], default_rect[3]

        # Validate in Win32 physical pixels (matching GetWindowRect / SetWindowPos across DPI & multi-monitor)
        vx = vy = 0
        vw = vh = 0
        work_left = work_top = 0
        work_w = work_h = 0
        try:
            vx = int(user32.GetSystemMetrics(76))  # SM_XVIRTUALSCREEN
            vy = int(user32.GetSystemMetrics(77))  # SM_YVIRTUALSCREEN
            vw = int(user32.GetSystemMetrics(78))  # SM_CXVIRTUALSCREEN
            vh = int(user32.GetSystemMetrics(79))  # SM_CYVIRTUALSCREEN
            work = wintypes.RECT()
            if user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(work), 0):  # SPI_GETWORKAREA
                work_left, work_top = int(work.left), int(work.top)
                work_w = int(work.right - work.left)
                work_h = int(work.bottom - work.top)
        except Exception:
            pass

        if vw <= 0 or vh <= 0 or work_w <= 0 or work_h <= 0:
            screen = QGuiApplication.primaryScreen()
            geo = screen.availableGeometry() if screen else None
            dpr = float(screen.devicePixelRatio() or 1.0) if screen else 1.0
            work_left = int(round(geo.x() * dpr)) if geo else 0
            work_top = int(round(geo.y() * dpr)) if geo else 0
            work_w = int(round(geo.width() * dpr)) if geo else 1920
            work_h = int(round(geo.height() * dpr)) if geo else 1080
            if vw <= 0 or vh <= 0:
                vx, vy, vw, vh = work_left, work_top, work_w, work_h

        visible_on_desktop = (
            (x + w) > (vx + 80)
            and x < (vx + vw - 80)
            and y >= (vy - 40)
            and y < (vy + vh - 80)
        )
        if not visible_on_desktop:
            x = work_left + max(50, int((work_w - w) / 2))
            y = work_top + max(50, int((work_h - h) / 2))
        return x, y, w, h

    def closeEvent(self, event):
        """Stop background AI daemon and restore off-screen WeChat window on exit."""
        # 1) 先停掉界面监控，避免退出过程中的回调继续触发
        self.is_monitoring = False

        # 2) 关闭控制中心 = 连带停止后台 AI 自动回复守护进程（含清理 pid 文件）
        try:
            self.kill_bot_processes()
        except Exception:
            pass

        # 3) 把离屏中的微信召回桌面（静默还原，不抢焦点）
        try:
            self._restore_wechat_from_offscreen(
                bring_to_front=False, update_ui=False
            )
        except Exception:
            pass
        app_inst = QApplication.instance()
        if app_inst is not None:
            app_inst.removeEventFilter(self)
        super().closeEvent(event)

    def load_config(self):
        def _to_int(val, dft, lo=None, hi=None):
            try:
                out = int(dft) if (val is None or isinstance(val, bool)) else int(float(val))
            except Exception:
                out = int(dft)
            if lo is not None:
                out = max(lo, out)
            if hi is not None:
                out = min(hi, out)
            return out

        def _to_float(val, dft, lo=None, hi=None):
            try:
                out = float(dft) if (val is None or isinstance(val, bool)) else float(val)
            except Exception:
                out = float(dft)
            if lo is not None:
                out = max(lo, out)
            if hi is not None:
                out = min(hi, out)
            return out

        default = {
            "ai_engine": "openai_api",
            "openai_api": {
                "api_key": "",
                "api_base": "https://api.xiaomimimo.com/v1",
                "model": "mimo-v2.6-flash",
                "temperature": 0.7,
            },
            "system_prompt": DEFAULT_PROMPTS["🌟 真人日常 · 随和自然 (默认)"],
            "prompt_preset": "🌟 真人日常 · 随和自然 (默认)",
            "custom_prompt": DEFAULT_PROMPTS["✏️ 自由定制"],
            "friend_personas": {},
            "reply_prefix": "[AI自动回复] ",
            "include_prefix": False,
            "whitelist_mode": True,
            "whitelist": [],
            "blacklist": [
                "微信团队",
                "文件传输助手",
                "腾讯新闻",
                "微信支付",
                "服务通知",
                "订阅号消息",
            ],
            "reply_delay_seconds": 0.0,
            "check_interval_seconds": 0.8,
            "auto_focus_wechat": False,
            "ignored_keywords": [
                "按住鼠标",
                "语音输入文字",
                "按住说话",
                "按Enter发送",
                "发送(S)",
            ],
            "knowledge_base": {
                "enabled": True,
                "direct_threshold": 3000,
                "top_k": 3,
                "max_context_chars": 1800,
            },
            "enable_image_vision": True,
            "enable_voice_to_text": False,
        }
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    if isinstance(loaded, dict):
                        oa_default = dict(default["openai_api"])
                        default.update(loaded)
                        oa_loaded = default.get("openai_api")
                        if isinstance(oa_loaded, dict):
                            oa_default.update(oa_loaded)
                        # 兼容迁移遗留顶层键至 openai_api，并清除顶层冗余键防止覆盖 GUI 新配置
                        if not oa_default.get("api_key") and default.get("api_key"):
                            oa_default["api_key"] = str(default.get("api_key") or "")
                        if not oa_default.get("api_base") and default.get("api_url"):
                            oa_default["api_base"] = str(default.get("api_url") or "")
                        if not oa_default.get("model") and default.get("api_model"):
                            oa_default["model"] = str(default.get("api_model") or "")
                        for legacy_k in ("api_key", "api_url", "api_model"):
                            default.pop(legacy_k, None)
                        oa_default["temperature"] = _to_float(
                            oa_default.get("temperature", 0.7), 0.7, 0.0, 2.0
                        )
                        default["openai_api"] = oa_default
                    # 健壮性：手改配置可能把名单/人设写成 null/非预期类型，统一纠正防启动崩溃
                    fp = default.get("friend_personas")
                    default["friend_personas"] = (
                        {str(k): str(v) for k, v in fp.items() if k is not None and v is not None}
                        if isinstance(fp, dict)
                        else {}
                    )
                    wl = default.get("whitelist")
                    default["whitelist"] = (
                        [w for w in wl if isinstance(w, str)]
                        if isinstance(wl, list)
                        else []
                    )
                    bl = default.get("blacklist")
                    default["blacklist"] = (
                        [b for b in bl if isinstance(b, str)]
                        if isinstance(bl, list)
                        else []
                    )
                    kb_c = default.get("knowledge_base")
                    if not isinstance(kb_c, dict):
                        kb_merged = {
                            "enabled": True,
                            "direct_threshold": 3000,
                            "top_k": 3,
                            "max_context_chars": 1800,
                        }
                    else:
                        kb_merged = {
                            "enabled": True,
                            "direct_threshold": 3000,
                            "top_k": 3,
                            "max_context_chars": 1800,
                        }
                        kb_merged.update(kb_c)
                    kb_merged["enabled"] = bool(kb_merged.get("enabled", True))
                    kb_merged["direct_threshold"] = _to_int(
                        kb_merged.get("direct_threshold", 3000), 3000, 0, 100000
                    )
                    kb_merged["top_k"] = _to_int(
                        kb_merged.get("top_k", 3), 3, 1, 8
                    )
                    kb_merged["max_context_chars"] = _to_int(
                        kb_merged.get("max_context_chars", 1800), 1800, 500, 6000
                    )
                    default["knowledge_base"] = kb_merged
            except Exception as e:
                print(f"Error loading config: {e}")
                bak_note = ""
                try:
                    bak_name = f"wechat_config_dev.corrupt_{time.strftime('%Y%m%d_%H%M%S')}.bak"
                    bak_path = os.path.join(os.path.dirname(os.path.abspath(CONFIG_FILE)), bak_name)
                    shutil.copy2(CONFIG_FILE, bak_path)
                    bak_note = f"\n\n原文件已自动备份至：\n{bak_path}"
                except Exception:
                    pass
                self._config_load_error = (
                    f"读取配置文件 wechat_config_dev.json 失败（可能是手动编辑导致 JSON 语法错误）：\n{e}"
                    f"{bak_note}\n\n当前已临时加载默认配置，请核对并恢复您的 API Key 与好友白名单后再保存。"
                )
        return default

    def save_config(self) -> bool:
        """Persist self.config_data atomically to CONFIG_FILE with Windows sharing-retry."""
        tmp_path = None
        try:
            cfg_dir = os.path.dirname(os.path.abspath(CONFIG_FILE))
            fd, tmp_path = tempfile.mkstemp(
                prefix=".wechat_config_", suffix=".tmp", dir=cfg_dir
            )
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.config_data, f, ensure_ascii=False, indent=4)
                f.flush()
                os.fsync(f.fileno())
            last_err = None
            for attempt in range(5):
                try:
                    os.replace(tmp_path, CONFIG_FILE)
                    tmp_path = None
                    last_err = None
                    break
                except PermissionError as e:
                    last_err = e
                    time.sleep(0.03 * (attempt + 1))
            if last_err is not None:
                raise last_err
            return True
        except Exception as e:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
            self._alert_error("保存失败", f"保存配置文件失败: {e}")
            return False

    # ------------------------------------------------------------------
    # Settings <-> UI synchronization
    # ------------------------------------------------------------------
    def load_settings_to_ui(self):
        c = self.config_data
        oa = c.get("openai_api") or {}

        self.enginePage.entApiBase.setText(
            oa.get("api_base") or "https://api.xiaomimimo.com/v1"
        )
        self.enginePage.entApiKey.setText(oa.get("api_key") or "")
        self.enginePage.entModel.setText(oa.get("model") or "mimo-v2.6-flash")
        try:
            self.enginePage.spinTemp.setValue(float(oa.get("temperature", 0.7)))
        except Exception:
            self.enginePage.spinTemp.setValue(0.7)

        include_prefix = bool(c.get("include_prefix", False))
        self.enginePage.swPrefix.setChecked(include_prefix)
        self.enginePage.entPrefix.setEnabled(include_prefix)
        self.enginePage.entPrefix.setText(c.get("reply_prefix") or "[AI自动回复] ")
        try:
            self.enginePage.spinDelay.setValue(float(c.get("reply_delay_seconds") or 0.0))
        except Exception:
            self.enginePage.spinDelay.setValue(0.0)
        try:
            self.enginePage.spinInterval.setValue(
                float(c.get("check_interval_seconds") or 0.8)
            )
        except Exception:
            self.enginePage.spinInterval.setValue(0.8)

        self.enginePage.swImgVision.setChecked(bool(c.get("enable_image_vision", True)))
        self.enginePage.swVoiceText.setChecked(bool(c.get("enable_voice_to_text", False)))

        # Prompt & preset restoration (兼容旧版预设名称映射)
        sys_prompt = (c.get("system_prompt") or DEFAULT_PROMPTS[DEFAULT_PRESET_KEY]).strip()
        self.promptPage.txtPrompt.blockSignals(True)
        self.promptPage.txtPrompt.setPlainText(sys_prompt)
        self.promptPage.txtPrompt.blockSignals(False)
        self.promptPage.lblPromptChars.setText(f"{len(sys_prompt)} 字")

        raw_saved_preset = (c.get("prompt_preset") or "").strip()
        saved_preset = LEGACY_PRESET_MAP.get(raw_saved_preset, raw_saved_preset)
        target_preset = CUSTOM_PRESET_KEY
        if saved_preset and saved_preset in DEFAULT_PROMPTS:
            target_preset = saved_preset
        else:
            for k, v in DEFAULT_PROMPTS.items():
                if k != CUSTOM_PRESET_KEY and v.strip() == sys_prompt:
                    target_preset = k
                    break

        self.promptPage.cboPresets.blockSignals(True)
        idx = self.promptPage.cboPresets.findText(target_preset)
        if idx >= 0:
            self.promptPage.cboPresets.setCurrentIndex(idx)
        self.promptPage.cboPresets.blockSignals(False)

        if target_preset == CUSTOM_PRESET_KEY and sys_prompt:
            self.config_data["custom_prompt"] = sys_prompt
        elif "custom_prompt" not in self.config_data:
            self.config_data["custom_prompt"] = c.get(
                "custom_prompt", DEFAULT_PROMPTS[CUSTOM_PRESET_KEY]
            )

        self.refresh_friend_personas_table()

        # Whitelist / Blacklist
        self.whitelistPage.swWlMode.blockSignals(True)
        self.whitelistPage.swWlMode.setChecked(bool(c.get("whitelist_mode", True)))
        self.whitelistPage.swWlMode.blockSignals(False)

        self.whitelistPage.listWl.clear()
        for w in c.get("whitelist", []):
            self.whitelistPage.listWl.addItem(w)

        self.whitelistPage.listBl.clear()
        for b in c.get("blacklist", []):
            self.whitelistPage.listBl.addItem(b)

        # Knowledge base
        kb_c = c.get("knowledge_base") or {}
        self.kbPage.swKbEnabled.blockSignals(True)
        self.kbPage.swKbEnabled.setChecked(bool(kb_c.get("enabled", True)))
        self.kbPage.swKbEnabled.blockSignals(False)
        self.kbPage.spinKbTopK.setValue(_safe_int(kb_c.get("top_k", 3), 3, 1, 8))
        self.kbPage.spinKbMaxChars.setValue(
            _safe_int(kb_c.get("max_context_chars", 1800), 1800, 500, 6000)
        )
        self.refresh_kb_list()

    def save_ui_to_config(self, show_msg: bool = True):
        self.config_data["ai_engine"] = "openai_api"
        old_oa = (
            dict(self.config_data.get("openai_api"))
            if isinstance(self.config_data.get("openai_api"), dict)
            else {}
        )
        old_oa.update({
            "api_key": self.enginePage.entApiKey.text().strip(),
            "api_base": self.enginePage.entApiBase.text().strip(),
            "model": self.enginePage.entModel.text().strip(),
            "temperature": round(float(self.enginePage.spinTemp.value()), 2),
        })
        self.config_data["openai_api"] = old_oa
        for legacy_k in ("api_key", "api_url", "api_model"):
            self.config_data.pop(legacy_k, None)
        self.config_data["include_prefix"] = bool(self.enginePage.swPrefix.isChecked())
        self.config_data["reply_prefix"] = self.enginePage.entPrefix.text()
        self.config_data["reply_delay_seconds"] = round(
            float(self.enginePage.spinDelay.value()), 1
        )
        self.config_data["check_interval_seconds"] = round(
            float(self.enginePage.spinInterval.value()), 1
        )
        self.config_data["enable_image_vision"] = bool(
            self.enginePage.swImgVision.isChecked()
        )
        self.config_data["enable_voice_to_text"] = bool(
            self.enginePage.swVoiceText.isChecked()
        )

        cur_prompt = self.promptPage.txtPrompt.toPlainText().strip()
        cur_preset = self.promptPage.cboPresets.currentText()
        self.config_data["system_prompt"] = cur_prompt
        self.config_data["prompt_preset"] = cur_preset
        if cur_preset == CUSTOM_PRESET_KEY or cur_prompt not in DEFAULT_PROMPTS.values():
            self.config_data["custom_prompt"] = cur_prompt

        self.config_data["whitelist_mode"] = bool(self.whitelistPage.swWlMode.isChecked())
        self.config_data["whitelist"] = [
            self.whitelistPage.listWl.item(i).text()
            for i in range(self.whitelistPage.listWl.count())
        ]
        self.config_data["blacklist"] = [
            self.whitelistPage.listBl.item(i).text()
            for i in range(self.whitelistPage.listBl.count())
        ]

        old_kb = (
            dict(self.config_data.get("knowledge_base"))
            if isinstance(self.config_data.get("knowledge_base"), dict)
            else {}
        )
        old_kb.update({
            "enabled": bool(self.kbPage.swKbEnabled.isChecked()),
            "direct_threshold": _safe_int(
                old_kb.get("direct_threshold", 3000), 3000, 0, 100000
            ),
            "top_k": _safe_int(self.kbPage.spinKbTopK.value(), 3, 1, 8),
            "max_context_chars": _safe_int(
                self.kbPage.spinKbMaxChars.value(), 1800, 500, 6000
            ),
        })
        self.config_data["knowledge_base"] = old_kb

        if self.save_config():
            self.refresh_kb_list()
            if show_msg:
                self._toast_success(
                    "保存成功", "配置已成功写入，后台 AI 守护进程将自动应用最新设置。"
                )

    # ------------------------------------------------------------------
    # Prompt & friend personas handlers
    # ------------------------------------------------------------------
    def on_prompt_text_change(self):
        cur_text = self.promptPage.txtPrompt.toPlainText().strip()
        self.promptPage.lblPromptChars.setText(f"{len(cur_text)} 字")
        cur_preset = self.promptPage.cboPresets.currentText()
        if cur_preset == CUSTOM_PRESET_KEY:
            self.config_data["custom_prompt"] = cur_text
        elif cur_preset in DEFAULT_PROMPTS and cur_text != DEFAULT_PROMPTS[cur_preset].strip():
            self.config_data["custom_prompt"] = cur_text
            self.promptPage.cboPresets.blockSignals(True)
            idx = self.promptPage.cboPresets.findText(CUSTOM_PRESET_KEY)
            if idx >= 0:
                self.promptPage.cboPresets.setCurrentIndex(idx)
            self.promptPage.cboPresets.blockSignals(False)

    def on_preset_change(self, name: str):
        cur_text = self.promptPage.txtPrompt.toPlainText().strip()
        if cur_text and cur_text not in DEFAULT_PROMPTS.values():
            self.config_data["custom_prompt"] = cur_text

        if name == "✏️ 自由定制":
            custom_text = (self.config_data.get("custom_prompt") or "").strip()
            if not custom_text:
                custom_text = (
                    cur_text
                    if (cur_text and cur_text not in DEFAULT_PROMPTS.values())
                    else DEFAULT_PROMPTS["✏️ 自由定制"]
                )
            self.promptPage.txtPrompt.blockSignals(True)
            self.promptPage.txtPrompt.setPlainText(custom_text)
            self.promptPage.txtPrompt.blockSignals(False)
            self.config_data["custom_prompt"] = custom_text
            self.promptPage.lblPromptChars.setText(f"{len(custom_text)} 字")
        elif name in DEFAULT_PROMPTS:
            val = DEFAULT_PROMPTS[name]
            self.promptPage.txtPrompt.blockSignals(True)
            self.promptPage.txtPrompt.setPlainText(val)
            self.promptPage.txtPrompt.blockSignals(False)
            self.promptPage.lblPromptChars.setText(f"{len(val)} 字")

    def _sync_personas_table_heights(self):
        tbl = self.promptPage.tblPersonas
        if tbl.columnWidth(1) >= 200:
            tbl.resizeRowsToContents()
            for r in range(tbl.rowCount()):
                tbl.setRowHeight(r, max(40, tbl.rowHeight(r) + 10))
        else:
            for r in range(tbl.rowCount()):
                tbl.setRowHeight(r, 48)
        header_h = tbl.horizontalHeader().height() or 36
        rows_h = sum(tbl.rowHeight(r) for r in range(tbl.rowCount()))
        tbl.setMinimumHeight(max(255, min(420, header_h + rows_h + 16)))

    def refresh_friend_personas_table(self):
        fp = self.config_data.get("friend_personas")
        if not isinstance(fp, dict):
            fp = {}
        tbl = self.promptPage.tblPersonas
        tbl.setRowCount(len(fp))
        for row, (friend, desc) in enumerate(fp.items()):
            tbl.setItem(row, 0, QTableWidgetItem(str(friend)))
            tbl.setItem(row, 1, QTableWidgetItem(str(desc)))
        self._sync_personas_table_heights()

    def add_friend_persona(self):
        wl = list(self.config_data.get("whitelist") or [])
        dlg = PersonaEditDialog(
            whitelist_candidates=wl,
            persona_templates=PERSONA_QUICK_TEMPLATES,
            parent=self,
        )
        try:
            if dlg.exec():
                friend, desc = dlg.get_persona_data()
                fp = self.config_data.get("friend_personas")
                old_fp = dict(fp) if isinstance(fp, dict) else {}
                if friend in old_fp:
                    if not self._confirm_action(
                        "覆盖确认",
                        f"好友【{friend}】已存在专属人设，确定要覆盖原有人设吗？",
                    ):
                        return
                new_fp = dict(old_fp)
                new_fp[friend] = desc
                self.config_data["friend_personas"] = new_fp
                if self.save_config():
                    self.refresh_friend_personas_table()
                    self._toast_success("已添加专属人设", f"已为【{friend}】设置专属风格。")
                else:
                    self.config_data["friend_personas"] = old_fp
        finally:
            dlg.deleteLater()

    def edit_friend_persona(self):
        tbl = self.promptPage.tblPersonas
        row = tbl.currentRow()
        if row < 0:
            self._toast_info("提示", "请先在表格中选中一位好友人设。")
            return
        friend = tbl.item(row, 0).text()
        desc = tbl.item(row, 1).text()
        dlg = PersonaEditDialog(
            friend_name=friend,
            persona_desc=desc,
            edit_mode=True,
            persona_templates=PERSONA_QUICK_TEMPLATES,
            parent=self,
        )
        try:
            if dlg.exec():
                _, new_desc = dlg.get_persona_data()
                fp = self.config_data.get("friend_personas")
                old_fp = dict(fp) if isinstance(fp, dict) else {}
                new_fp = dict(old_fp)
                new_fp[friend] = new_desc
                self.config_data["friend_personas"] = new_fp
                if self.save_config():
                    self.refresh_friend_personas_table()
                    self._toast_success("已更新人设", f"【{friend}】专属人设已更新。")
                else:
                    self.config_data["friend_personas"] = old_fp
        finally:
            dlg.deleteLater()

    def delete_friend_persona(self):
        tbl = self.promptPage.tblPersonas
        row = tbl.currentRow()
        if row < 0:
            self._toast_info("提示", "请先在表格中选中要删除的好友人设。")
            return
        friend = tbl.item(row, 0).text()
        if not self._confirm_action("确认删除", f"确定要删除好友【{friend}】的专属人设吗？"):
            return
        fp = self.config_data.get("friend_personas")
        if isinstance(fp, dict) and friend in fp:
            old_fp = dict(fp)
            del fp[friend]
            if self.save_config():
                self.refresh_friend_personas_table()
                self._toast_info("已删除", f"已移除【{friend}】的专属人设。")
            else:
                self.config_data["friend_personas"] = old_fp

    # ------------------------------------------------------------------
    # Whitelist / Blacklist handlers
    # ------------------------------------------------------------------
    def _on_whitelist_mode_toggled(self, checked: bool):
        old_val = bool(self.config_data.get("whitelist_mode", True))
        new_val = bool(checked)
        if old_val == new_val:
            return
        self.config_data["whitelist_mode"] = new_val
        if not self.save_config():
            self.config_data["whitelist_mode"] = old_val
            self.whitelistPage.swWlMode.blockSignals(True)
            self.whitelistPage.swWlMode.setChecked(old_val)
            self.whitelistPage.swWlMode.blockSignals(False)

    def add_whitelist(self):
        val = self.whitelistPage.entAddWl.text().strip()
        if not val:
            return
        if val not in self.config_data["whitelist"]:
            self.config_data["whitelist"].append(val)
            if self.save_config():
                self.whitelistPage.listWl.addItem(val)
                self.whitelistPage.entAddWl.clear()
            else:
                self.config_data["whitelist"].remove(val)
        else:
            self.whitelistPage.entAddWl.clear()

    def del_whitelist(self):
        row = self.whitelistPage.listWl.currentRow()
        if row < 0:
            return
        item = self.whitelistPage.listWl.item(row)
        if not item:
            return
        val = item.text()
        old_wl = list(self.config_data["whitelist"])
        if val in self.config_data["whitelist"]:
            self.config_data["whitelist"].remove(val)
            if self.save_config():
                self.whitelistPage.listWl.takeItem(row)
            else:
                self.config_data["whitelist"] = old_wl
        else:
            self.whitelistPage.listWl.takeItem(row)

    def add_blacklist(self):
        val = self.whitelistPage.entAddBl.text().strip()
        if not val:
            return
        if val not in self.config_data["blacklist"]:
            self.config_data["blacklist"].append(val)
            if self.save_config():
                self.whitelistPage.listBl.addItem(val)
                self.whitelistPage.entAddBl.clear()
            else:
                self.config_data["blacklist"].remove(val)
        else:
            self.whitelistPage.entAddBl.clear()

    def del_blacklist(self):
        row = self.whitelistPage.listBl.currentRow()
        if row < 0:
            return
        item = self.whitelistPage.listBl.item(row)
        if not item:
            return
        val = item.text()
        old_bl = list(self.config_data["blacklist"])
        if val in self.config_data["blacklist"]:
            self.config_data["blacklist"].remove(val)
            if self.save_config():
                self.whitelistPage.listBl.takeItem(row)
            else:
                self.config_data["blacklist"] = old_bl
        else:
            self.whitelistPage.listBl.takeItem(row)

    # ------------------------------------------------------------------
    # Knowledge base handlers
    # ------------------------------------------------------------------
    def _on_kb_enabled_toggled(self, checked: bool):
        kb_c = self.config_data.get("knowledge_base")
        if not isinstance(kb_c, dict):
            kb_c = {
                "enabled": True,
                "direct_threshold": 3000,
                "top_k": 3,
                "max_context_chars": 1800,
            }
            self.config_data["knowledge_base"] = kb_c
        old_val = bool(kb_c.get("enabled", True))
        new_val = bool(checked)
        if old_val == new_val:
            return
        kb_c["enabled"] = new_val
        if not self.save_config():
            kb_c["enabled"] = old_val
            self.kbPage.swKbEnabled.blockSignals(True)
            self.kbPage.swKbEnabled.setChecked(old_val)
            self.kbPage.swKbEnabled.blockSignals(False)

    def _save_kb_params(self, show_msg: bool = False) -> bool:
        old_kb = (
            dict(self.config_data.get("knowledge_base"))
            if isinstance(self.config_data.get("knowledge_base"), dict)
            else {}
        )
        new_kb = dict(old_kb)
        new_kb.update({
            "enabled": bool(self.kbPage.swKbEnabled.isChecked()),
            "direct_threshold": _safe_int(
                old_kb.get("direct_threshold", 3000), 3000, 0, 100000
            ),
            "top_k": _safe_int(self.kbPage.spinKbTopK.value(), 3, 1, 8),
            "max_context_chars": _safe_int(
                self.kbPage.spinKbMaxChars.value(), 1800, 500, 6000
            ),
        })
        self.config_data["knowledge_base"] = new_kb
        if self.save_config():
            self.refresh_kb_list()
            if show_msg:
                self._toast_success("保存成功", "知识库检索参数已保存并热生效。")
            return True
        self.config_data["knowledge_base"] = old_kb
        return False

    def _selected_kb_doc_id(self) -> str | None:
        row = self.kbPage.tblKb.currentRow()
        if row < 0:
            return None
        item = self.kbPage.tblKb.item(row, 1)
        return item.data(Qt.UserRole) if item else None

    def refresh_kb_list(self):
        tbl = self.kbPage.tblKb
        tbl.setRowCount(0)
        if kb_engine is None:
            self.kbPage.lblKbStats.setText("⚠️ 未找到 knowledge_base.py 模块")
            self.kbPage.lblKbStats.setTextColor("#c0392b", "#f87171")
            return

        mgr = kb_engine.get_manager()
        docs = mgr.list_documents()
        tbl.setRowCount(len(docs))
        for r, d in enumerate(docs):
            st = "✅ 启用" if d["enabled"] else "⬜ 停用"
            st_item = QTableWidgetItem(st)
            st_item.setTextAlignment(Qt.AlignCenter)

            name_item = QTableWidgetItem(str(d["name"]))
            name_item.setData(Qt.UserRole, d["id"])

            ext_item = QTableWidgetItem(str(d["ext"]))
            ext_item.setTextAlignment(Qt.AlignCenter)

            chars_item = QTableWidgetItem(str(d["char_count"]))
            chars_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            chunks_item = QTableWidgetItem(str(d["chunk_count"]))
            chunks_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            added_item = QTableWidgetItem(str(d["added_at"]))
            added_item.setTextAlignment(Qt.AlignCenter)

            tbl.setItem(r, 0, st_item)
            tbl.setItem(r, 1, name_item)
            tbl.setItem(r, 2, ext_item)
            tbl.setItem(r, 3, chars_item)
            tbl.setItem(r, 4, chunks_item)
            tbl.setItem(r, 5, added_item)

        kb_cfg = self.config_data.get("knowledge_base") or {}
        stats = mgr.get_stats(
            direct_threshold=_safe_int(kb_cfg.get("direct_threshold", 3000), 3000, 0, 100000)
        )
        mode_map = {
            "empty": "空库(未生效)",
            "direct": "小文档直通全量",
            "bm25": "大文档BM25智能检索",
        }
        mode_txt = mode_map.get(stats["mode"], stats["mode"])
        self.kbPage.lblKbStats.setText(
            f"已启用: {stats['enabled_docs']}/{stats['total_docs']} 份 | "
            f"{stats['enabled_chars']} 字 | 模式: {mode_txt}"
        )
        if stats["enabled_docs"] > 0:
            self.kbPage.lblKbStats.setTextColor("#107c41", "#34d399")
        else:
            self.kbPage.lblKbStats.setTextColor("#6b7280", "#9ca3af")

    def kb_upload_files(self):
        if kb_engine is None:
            self._alert_error("错误", "知识库核心模块 knowledge_base.py 未加载！")
            return
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "选择要上传的知识库文件（支持多选）",
            WORKSPACE_DIR,
            "所有支持格式 (*.txt *.md *.docx *.csv *.pdf);;"
            "文本 / Markdown (*.txt *.md);;Word 文档 (*.docx);;"
            "CSV 表格 (*.csv);;PDF 文档 (*.pdf);;所有文件 (*.*)",
        )
        if not paths:
            return
        mgr = kb_engine.get_manager()
        ok_list, fail_list = [], []
        for p in paths:
            try:
                doc = mgr.add_file(p)
                ok_list.append(
                    f"{doc['name']} ({doc['char_count']} 字 / {doc['chunk_count']} 段)"
                )
            except Exception as e:
                fail_list.append(f"{os.path.basename(p)}: {e}")

        self.refresh_kb_list()
        if ok_list and not fail_list:
            self._toast_success(
                "导入成功", f"成功导入 {len(ok_list)} 份知识库文件（已自动热生效）。"
            )
        elif ok_list and fail_list:
            self._alert_error(
                "部分导入成功",
                f"✅ 成功 ({len(ok_list)}):\n"
                + "\n".join(ok_list)
                + f"\n\n❌ 失败 ({len(fail_list)}):\n"
                + "\n".join(fail_list),
            )
        else:
            self._alert_error("导入失败", "\n".join(fail_list))

    def kb_new_note_dialog(self):
        if kb_engine is None:
            self._alert_error("错误", "知识库核心模块 knowledge_base.py 未加载！")
            return
        dlg = NewNoteDialog(self)
        try:
            if dlg.exec():
                title, body = dlg.get_note_data()
                try:
                    doc = kb_engine.get_manager().add_text_note(title, body)
                    self.refresh_kb_list()
                    self._toast_success(
                        "保存成功",
                        f"已保存笔记【{doc['name']}】({doc['char_count']} 字)，AI 回复已自动生效！",
                    )
                except Exception as e:
                    self._alert_error("保存失败", str(e))
        finally:
            dlg.deleteLater()

    def kb_toggle_selected(self):
        if kb_engine is None:
            return
        doc_id = self._selected_kb_doc_id()
        if not doc_id:
            self._toast_info("提示", "请先在列表中选中一份文档。")
            return
        try:
            kb_engine.get_manager().toggle_document(doc_id)
            self.refresh_kb_list()
            for r in range(self.kbPage.tblKb.rowCount()):
                item = self.kbPage.tblKb.item(r, 1)
                if item and item.data(Qt.UserRole) == doc_id:
                    self.kbPage.tblKb.selectRow(r)
                    break
        except Exception as e:
            self._alert_error("操作失败", f"切换文档启用状态失败: {e}")

    def kb_preview_selected(self):
        if kb_engine is None:
            return
        doc_id = self._selected_kb_doc_id()
        if not doc_id:
            self._toast_info("提示", "请先选中要预览的文档。")
            return
        doc = kb_engine.get_manager().get_document(doc_id)
        if not doc:
            return
        dlg = ChunkPreviewDialog(doc, self)
        try:
            dlg.exec()
        finally:
            dlg.deleteLater()

    def kb_delete_selected(self):
        if kb_engine is None:
            return
        doc_id = self._selected_kb_doc_id()
        if not doc_id:
            self._toast_info("提示", "请先选中要删除的文档。")
            return
        row = self.kbPage.tblKb.currentRow()
        doc_name = self.kbPage.tblKb.item(row, 1).text()
        if not self._confirm_action(
            "确认删除",
            f"确定要从知识库中删除【{doc_name}】吗？\n（不会影响您电脑原位置的源文件）",
        ):
            return
        try:
            kb_engine.get_manager().delete_document(doc_id)
            self.refresh_kb_list()
            self._toast_info("已删除", f"知识库文档【{doc_name}】已移除。")
        except Exception as e:
            self._alert_error("删除失败", f"移除知识库文档失败: {e}")

    def kb_open_folder(self):
        if kb_engine is None:
            return
        kb_dir = kb_engine.get_manager().kb_dir
        os.makedirs(kb_dir, exist_ok=True)
        try:
            os.startfile(kb_dir)
        except Exception as e:
            self._alert_error("错误", f"打开目录失败: {e}")

    def kb_run_search_test(self):
        if kb_engine is None:
            return
        q = self.kbPage.entKbQuery.text().strip()
        if not q:
            self._toast_warning("提示", "请输入测试问题！")
            return
        self._save_kb_params(show_msg=False)
        kb_cfg = self.config_data.get("knowledge_base") or {}
        try:
            res = kb_engine.retrieve_for_query(q, kb_cfg)
        except Exception as e:
            self._alert_error("检索失败", f"知识库检索异常: {e}")
            return

        mode = res.get("mode", "")
        ms = res.get("elapsed_ms", 0)
        hits = res.get("hits", [])
        if mode == "disabled":
            out = "⚠️ 个人知识库总开关当前处于关闭状态。"
        elif mode == "empty":
            out = "📭 当前没有已启用的知识库文档，请先上传文件或新建笔记。"
        elif mode == "direct":
            names = ", ".join(h["doc_name"] for h in hits)
            out = (
                f"✅ [小文档直通模式 | {ms}ms] 已全量挂载 {len(hits)} 份文档"
                f"（{res.get('total_enabled_chars', 0)} 字）：{names}"
            )
        elif mode == "no_match":
            out = (
                f"ℹ️ [BM25 智能检索 | {ms}ms] 未匹配到相关片段"
                "（AI 将自动忽略知识库，按日常语气正常聊天）。"
            )
        else:
            lines = [f"✅ [BM25 智能检索 | {ms}ms] 命中 {len(hits)} 段参考资料："]
            for i, h in enumerate(hits, 1):
                snippet = h["text"].replace("\n", " ")[:95]
                lines.append(
                    f"  {i}. 《{h['doc_name']}》(分值 {h['score']})：{snippet}..."
                )
            out = "\n".join(lines)

        self.kbPage.txtKbTestOut.setPlainText(out)

    # ------------------------------------------------------------------
    # Sandbox multimodal test handlers
    # ------------------------------------------------------------------
    def pick_sandbox_image(self):
        p, _ = QFileDialog.getOpenFileName(
            self,
            "选择测试图片（用于验证多模态看图回复）",
            WORKSPACE_DIR,
            "图片文件 (*.jpg *.jpeg *.png *.webp *.bmp *.gif);;所有文件 (*.*)",
        )
        if p:
            self.sandbox_img_path = p
            self.sandboxPage.lblTestImg.setText(f"✅ 已附带: {os.path.basename(p)}")
            self.sandboxPage.lblTestImg.setTextColor("#107c41", "#34d399")
            pix = QPixmap(p)
            if not pix.isNull():
                scaled = pix.scaled(
                    200, 120, Qt.KeepAspectRatio, Qt.SmoothTransformation
                )
                self.sandboxPage.lblImgThumb.setPixmap(scaled)
                self.sandboxPage.lblImgThumb.show()
            else:
                self.sandboxPage.lblImgThumb.clear()
                self.sandboxPage.lblImgThumb.hide()

    def clear_sandbox_image(self):
        self.sandbox_img_path = ""
        self.sandboxPage.lblTestImg.setText(
            "未附带图片（选择本地图片可测试视觉模型看图回复）"
        )
        self.sandboxPage.lblTestImg.clearTextColor()
        self.sandboxPage.lblImgThumb.clear()
        self.sandboxPage.lblImgThumb.hide()

    def run_sandbox_test(self):
        if not self.sandboxPage.btnRunTest.isEnabled():
            return
        sender = self.sandboxPage.entTestSender.text().strip() or "测试好友"
        msg = self.sandboxPage.entTestMsg.text().strip()
        img_path = self.sandbox_img_path or ""
        if not msg and not img_path:
            self._toast_warning("提示", "请输入发送内容，或先附带一张测试图片！")
            return

        self.save_ui_to_config(show_msg=False)
        oa = self.config_data.get("openai_api") or {}
        api_key = (oa.get("api_key") or "").strip()
        api_base = (
            oa.get("api_base") or "https://api.xiaomimimo.com/v1"
        ).strip().rstrip("/")
        model = oa.get("model") or "mimo-v2.6-flash"
        temperature = _safe_float(oa.get("temperature", 0.7), 0.7, 0.0, 2.0)

        if not api_key:
            self.sandboxPage.txtTestOut.setPlainText(
                "❌ 请先在【AI 引擎】设置中填入有效的 API Key！"
            )
            return

        self.sandboxPage.btnRunTest.setEnabled(False)
        self.sandboxPage.btnRunTest.setText("正在生成中...")
        self.sandboxPage.ringLoading.show()
        self.sandboxPage.txtTestOut.setPlainText(
            "🤖 正在后台调用大模型生成回复，界面保持流畅响应...\n"
        )

        base_prompt = self.config_data.get("system_prompt") or DEFAULT_PROMPTS.get(
            DEFAULT_PRESET_KEY, ""
        )
        persona_desc, matched_key, is_default_fallback = resolve_friend_persona(
            self.config_data, sender
        )
        kb_cfg = dict(self.config_data.get("knowledge_base") or {})
        url = (
            api_base
            if api_base.endswith("/chat/completions")
            else f"{api_base}/chat/completions"
        )
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        def _worker():
            t0 = time.time()
            now_time = time.strftime("%H:%M")
            output_rule = (
                "【微信输出底线】：只输出最终发给对方的一段自然微信口语；"
                "禁止括号心理或动作描写，禁止 Markdown 符号与分点列表，禁止透露 AI 或机器人身份。"
            )
            if persona_desc and not is_default_fallback:
                prompt = (
                    f"{base_prompt}\n"
                    f"【当前互动好友】：好友【{sender}】，当前时间{now_time}。\n"
                    f"【该好友专属人设（最高优先级）】：{persona_desc}\n"
                    f"【优先级规则】：若上述【该好友专属人设】的称呼、关系定位或语气风格与前文全局人设存在冲突，"
                    f"必须严格以【该好友专属人设】为准覆盖执行，仅继承通用的去AI味与防暴露底线。\n"
                    f"{output_rule}"
                )
            elif persona_desc and is_default_fallback:
                prompt = (
                    f"{base_prompt}\n"
                    f"【当前互动好友】：好友【{sender}】，当前时间{now_time}。\n"
                    f"【默认好友人设补充】：{persona_desc}\n"
                    f"{output_rule}"
                )
            else:
                prompt = (
                    f"{base_prompt}\n"
                    f"【当前互动好友】：好友【{sender}】，当前时间{now_time}。\n"
                    f"{output_rule}"
                )
            kb_status_line = "未启用"
            if kb_engine is not None and kb_cfg.get("enabled", True):
                try:
                    kb_res = kb_engine.retrieve_for_query(msg, kb_cfg)
                    kb_block = kb_engine.build_kb_prompt_block(kb_res)
                    if kb_block:
                        prompt += kb_block
                        if kb_res.get("mode") == "direct":
                            kb_status_line = (
                                f"直通全量挂载 ({kb_res.get('total_enabled_docs', 0)} 份 / "
                                f"{kb_res.get('total_enabled_chars', 0)} 字)"
                            )
                        else:
                            hit_names = list(
                                dict.fromkeys(
                                    h.get("doc_name", "")
                                    for h in kb_res.get("hits", [])
                                )
                            )
                            kb_status_line = (
                                f"BM25 命中 {len(kb_res.get('hits', []))} 段 "
                                f"({', '.join(hit_names[:3])})"
                            )
                    elif kb_res.get("mode") == "empty":
                        kb_status_line = "已开启（暂未上传启用文档）"
                    else:
                        kb_status_line = "已开启（未命中相关片段，按日常对话回复）"
                except Exception as e:
                    kb_status_line = f"检索异常已降级 ({e})"

            user_content = msg
            img_status_line = ""
            req_timeout = 12
            img_encoded_ok = False
            if img_path:
                if mv_engine is None:
                    img_status_line = "\n[⚠️ 未加载多模态视觉模块 media_vision.py，无法发送图片]"
                else:
                    try:
                        data_url, _ = mv_engine.encode_image_file_to_data_url(img_path)
                        user_content = mv_engine.build_multimodal_user_content(
                            msg, [{"data_url": data_url}]
                        )
                        img_status_line = f"\n[🖼️ 附带图片: {os.path.basename(img_path)}]"
                        req_timeout = 25
                        img_encoded_ok = True
                    except Exception as e:
                        img_status_line = f"\n[⚠️ 图片编码失败: {e}]"

            if not msg and not img_encoded_ok:
                result_text = (
                    "❌ 测试未发出：当前未输入文字且测试图片读取/编码失败，请重新选择有效图片或输入文字。"
                    f"{img_status_line}"
                )
                if self.is_monitoring:
                    try:
                        self._signals.sandboxFinished.emit(result_text)
                    except RuntimeError:
                        pass
                return

            include_prefix_snap = bool(self.config_data.get("include_prefix", False))
            reply_prefix_snap = str(self.config_data.get("reply_prefix", "") or "")
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": user_content},
                ],
                "temperature": temperature,
            }
            try:
                res = requests.post(
                    url, headers=headers, json=payload, timeout=req_timeout
                )
                if res.status_code == 200:
                    data = res.json()
                    raw_reply = data["choices"][0]["message"]["content"] or ""
                    reply = re.sub(r"<think>.*?</think>", "", raw_reply, flags=re.DOTALL | re.IGNORECASE)
                    reply = re.sub(r"<think>.*$", "", reply, flags=re.DOTALL | re.IGNORECASE)
                    reply = re.sub(r"(?m)^\s{0,3}#{1,6}\s+", "", reply)
                    reply = re.sub(r"\*\*(.+?)\*\*", r"\1", reply, flags=re.DOTALL)
                    reply = re.sub(r"__(.+?)__", r"\1", reply, flags=re.DOTALL)
                    reply = re.sub(r"`([^`]+)`", r"\1", reply)
                    reply = reply.strip()
                    if (reply.startswith('"') and reply.endswith('"')) or (reply.startswith("“") and reply.endswith("”")):
                        if len(reply) >= 2:
                            reply = reply[1:-1].strip()
                    if include_prefix_snap and reply_prefix_snap and reply:
                        reply = f"{reply_prefix_snap}{reply}"
                    dur = round(time.time() - t0, 2)
                    if persona_desc and not is_default_fallback:
                        persona_tag = f"\n[🎭 专属人设: 已命中「{matched_key}」（最高优先级覆盖）]"
                    elif persona_desc and is_default_fallback:
                        persona_tag = "\n[🎭 专属人设: 已回落「默认」兜底]"
                    else:
                        persona_tag = ""
                    result_text = (
                        f"{reply}\n\n"
                        f"[📚 知识库: {kb_status_line}]"
                        f"{persona_tag}"
                        f"{img_status_line}\n"
                        f"[⏱️ 耗时: {dur} 秒]"
                    )
                else:
                    result_text = (
                        f"❌ API 请求失败 (状态码 {res.status_code}):\n{res.text}"
                    )
            except Exception as e:
                result_text = f"❌ 请求大模型出错: {e}"

            if self.is_monitoring:
                try:
                    self._signals.sandboxFinished.emit(result_text)
                except RuntimeError:
                    pass

        threading.Thread(target=_worker, daemon=True).start()

    def _on_sandbox_finished(self, result_text: str):
        self.sandboxPage.txtTestOut.setPlainText(result_text)
        self.sandboxPage.ringLoading.hide()
        self.sandboxPage.btnRunTest.setEnabled(True)
        self.sandboxPage.btnRunTest.setText("触发 AI 拟真回复测试")

    # ------------------------------------------------------------------
    # Process lifecycle & Win32 off-screen WeChat controls
    # ------------------------------------------------------------------
    @staticmethod
    def _iter_candidate_pids() -> list[int]:
        """Enumerate PIDs via Win32 Toolhelp32 snapshot filtered to Python/bot executables."""
        my_pid = os.getpid()
        pids: list[int] = []
        snap = _kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if snap and snap != INVALID_HANDLE_VALUE:
            try:
                pe = PROCESSENTRY32W()
                pe.dwSize = ctypes.sizeof(PROCESSENTRY32W)
                if _kernel32.Process32FirstW(snap, ctypes.byref(pe)):
                    while True:
                        pid = int(pe.th32ProcessID)
                        if pid != my_pid:
                            exe_name = pe.szExeFile.lower()
                            if "python" in exe_name or "wechat_ai_bot" in exe_name:
                                pids.append(pid)
                        if not _kernel32.Process32NextW(snap, ctypes.byref(pe)):
                            break
                return pids
            except Exception:
                pass
            finally:
                _kernel32.CloseHandle(snap)

        for p in psutil.process_iter(["pid", "name"]):
            try:
                pid = p.info["pid"]
                if pid == my_pid:
                    continue
                exe_name = (p.info.get("name") or "").lower()
                if "python" in exe_name or "wechat_ai_bot" in exe_name:
                    pids.append(pid)
            except Exception:
                pass
        return pids

    def is_target_bot_process(self, proc) -> bool:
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
                "gui",
                "控制中心",
                "wechat_bot_gui",
                "微信ai自动回复",
                "微信ai回复(开发版)",
                "微信ai回复（开发版）",
                "微信ai回复-开发版",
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
            if (
                "稳定版" in cmd_str
                or "稳定版" in exe_str
                or "wechat_ai_bot_stable" in cmd_str
            ):
                return False

            ws_norm = os.path.normcase(os.path.abspath(WORKSPACE_DIR))

            # 3. 精准命中当前工作目录的开发版后台守护核心 (源码模式与打包模式，严格目录全等防多目录串杀)
            if "python" in name:
                script_arg = None
                skip_next = False
                for arg in cmdline[1:]:
                    s = str(arg).strip().strip('"')
                    if not s:
                        continue
                    if skip_next:
                        skip_next = False
                        continue
                    if s in ("-m", "-c"):
                        script_arg = None
                        break
                    if s in ("-W", "-X", "-Q"):
                        skip_next = True
                        continue
                    if s.startswith("-"):
                        continue
                    script_arg = s
                    break
                if not script_arg or os.path.basename(script_arg).lower() != "wechat_ai_bot_dev.py":
                    return False
                if os.path.isabs(script_arg):
                    arg_dir = os.path.normcase(os.path.dirname(os.path.abspath(script_arg)))
                    return arg_dir == ws_norm
                try:
                    cwd_norm = os.path.abspath(proc.cwd())
                    resolved = os.path.normcase(
                        os.path.dirname(os.path.abspath(os.path.join(cwd_norm, script_arg)))
                    )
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

    def is_bot_running(self):
        my_pid = os.getpid()
        with self._bot_pid_lock:
            cached_pid = self._cached_bot_pid
        if cached_pid and cached_pid != my_pid:
            try:
                if psutil.pid_exists(cached_pid):
                    p = psutil.Process(cached_pid)
                    if self.is_target_bot_process(p):
                        return True, cached_pid
            except Exception:
                pass
            with self._bot_pid_lock:
                if self._cached_bot_pid == cached_pid:
                    self._cached_bot_pid = None

        if os.path.exists(PID_FILE):
            try:
                with open(PID_FILE, "r", encoding="utf-8") as f:
                    pid_str = f.read().strip()
                if pid_str:
                    pid = int(pid_str)
                    if pid != my_pid and psutil.pid_exists(pid):
                        p = psutil.Process(pid)
                        if self.is_target_bot_process(p):
                            with self._bot_pid_lock:
                                self._cached_bot_pid = pid
                            return True, pid
            except Exception:
                pass

        for pid in self._iter_candidate_pids():
            try:
                proc = psutil.Process(pid)
                if self.is_target_bot_process(proc):
                    with self._bot_pid_lock:
                        self._cached_bot_pid = pid
                    return True, pid
            except Exception:
                pass
        return False, None

    @staticmethod
    def _stop_proc_gracefully(proc) -> bool:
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

    def kill_bot_processes(self) -> bool:
        my_pid = os.getpid()
        with self._bot_pid_lock:
            self._cached_bot_pid = None
        all_stopped = True
        if os.path.exists(PID_FILE):
            pid_removed_ok = True
            try:
                with open(PID_FILE, "r", encoding="utf-8") as f:
                    pid_str = f.read().strip()
                if pid_str:
                    pid = int(pid_str)
                    if pid != my_pid and psutil.pid_exists(pid):
                        p = psutil.Process(pid)
                        if self.is_target_bot_process(p):
                            if not self._stop_proc_gracefully(p):
                                pid_removed_ok = False
                                all_stopped = False
            except Exception:
                pass
            if pid_removed_ok:
                try:
                    os.remove(PID_FILE)
                except Exception:
                    pass

        for pid in self._iter_candidate_pids():
            try:
                proc = psutil.Process(pid)
                if self.is_target_bot_process(proc):
                    if not self._stop_proc_gracefully(proc):
                        all_stopped = False
            except Exception:
                pass

        return all_stopped

    def _set_bot_buttons_enabled(self, enabled: bool):
        self.homePage.btnStart.setEnabled(enabled)
        self.homePage.btnStop.setEnabled(enabled)
        self.homePage.btnRestart.setEnabled(enabled)

    def _on_bot_action_finished(self, level: str, title: str, content: str):
        self._bot_action_busy = False
        self._set_bot_buttons_enabled(True)
        # 停止守护时微信已从离屏释放回原位，同步切换按钮文案（仅在主线程操作控件）
        if title == "已停止" and "还原回桌面" in (content or ""):
            try:
                self._last_ui_offscreen = False
                self.homePage.btnHideWx.setText("隐藏微信至离屏")
                self.homePage.btnHideWx.setIconName("hide")
            except Exception:
                pass
        if level == "success":
            self._toast_success(title, content)
        elif level == "info":
            self._toast_info(title, content)
        else:
            self._alert_error(title, content)

    def start_bot(self):
        if self._bot_action_busy:
            return
        self._bot_action_busy = True
        self._set_bot_buttons_enabled(False)
        self.save_ui_to_config(show_msg=False)

        # 方案 B：点击启动时只要微信尚未处于离屏空间（无论是最小化还是在桌面显示），
        # 就自动将其移入离屏，使后台守护进程拉起后立即恢复全速自动回复（仅在点击启动这一刻执行一次）。
        auto_offscreened = False
        try:
            wx_hwnd, _ = get_wechat_hwnd(force_refresh=True)
            if wx_hwnd:
                wx_rect = wintypes.RECT()
                user32.GetWindowRect(wx_hwnd, ctypes.byref(wx_rect))
                wx_iconic = bool(user32.IsIconic(wx_hwnd))
                # 已离屏则跳过重复移动；其余情况（最小化 / 桌面显示）一律自动移入离屏
                if wx_iconic or not _is_rect_offscreen(wx_rect):
                    self._move_wechat_offscreen(
                        wx_hwnd, rect=wx_rect, is_iconic=wx_iconic
                    )
                    auto_offscreened = True
        except Exception:
            auto_offscreened = False

        def _worker():
            com_hr = _ole32.CoInitializeEx(None, COINIT_APARTMENTTHREADED)
            try:
                self.kill_bot_processes()
                time.sleep(0.3)

                SW_HIDE = 0
                bot_exe = os.path.join(WORKSPACE_DIR, "wechat_ai_bot_dev.exe")
                if not os.path.exists(bot_exe):
                    bot_exe = os.path.join(WORKSPACE_DIR, "wechat_ai_bot.exe")
                if os.path.exists(bot_exe):
                    ret = int(
                        _shell32.ShellExecuteW(
                            None, "open", bot_exe, None, WORKSPACE_DIR, SW_HIDE
                        )
                        or 0
                    )
                elif getattr(sys, "frozen", False):
                    raise FileNotFoundError(
                        "未找到后台守护程序 wechat_ai_bot_dev.exe（打包目录不完整），无法启动！"
                    )
                else:
                    if not os.path.exists(BOT_SCRIPT):
                        raise FileNotFoundError(f"未找到后台脚本：{BOT_SCRIPT}")
                    py_exe = sys.executable
                    pyw_exe = re.sub(
                        r"python\.exe$", "pythonw.exe", py_exe, flags=re.IGNORECASE
                    )
                    launch_exe = pyw_exe if os.path.exists(pyw_exe) else py_exe
                    ret = int(
                        _shell32.ShellExecuteW(
                            None,
                            "open",
                            launch_exe,
                            f'"{BOT_SCRIPT}"',
                            WORKSPACE_DIR,
                            SW_HIDE,
                        )
                        or 0
                    )

                if ret > 32:
                    alive = False
                    for _ in range(10):
                        time.sleep(0.15)
                        running, _ = self.is_bot_running()
                        if running:
                            alive = True
                            break
                    if alive:
                        if auto_offscreened:
                            msg = (
                                "success",
                                "启动成功",
                                "微信已自动移入离屏空间，AI 自动回复守护进程已在后台静默启动！",
                            )
                        else:
                            msg = (
                                "success",
                                "启动成功",
                                "微信 AI 自动回复守护进程已在后台静默启动（无黑框模式）！",
                            )
                    else:
                        msg = (
                            "error",
                            "启动异常",
                            "进程拉起后很快退出，请点击“打开日志文件”排查是否缺少依赖或环境异常。",
                        )
                else:
                    msg = ("error", "启动失败", f"启动守护进程失败，系统返回码: {ret}")
            except Exception as e:
                msg = ("error", "启动失败", f"启动守护进程时出错: {e}")
            finally:
                if com_hr in (0, 1):
                    _ole32.CoUninitialize()

            if self.is_monitoring:
                try:
                    self._signals.botActionFinished.emit(*msg)
                except RuntimeError:
                    pass

        threading.Thread(target=_worker, daemon=True).start()

    def stop_bot(self):
        if self._bot_action_busy:
            return
        self._bot_action_busy = True
        self._set_bot_buttons_enabled(False)

        def _worker():
            try:
                self.kill_bot_processes()
                time.sleep(0.3)
                still_running, pid = self.is_bot_running()
                if still_running:
                    msg = (
                        "error",
                        "停止受阻",
                        f"后台进程 (PID {pid}) 未能终止（可能以更高权限运行），请以管理员身份重试或手动结束进程。",
                    )
                else:
                    # 停止守护 = 直接从离屏状态释放，把微信还原回启动前的桌面位置（不置顶不抢焦点）
                    restored = None
                    try:
                        restored = self._restore_wechat_from_offscreen(
                            bring_to_front=False, update_ui=False
                        )
                    except Exception:
                        restored = None
                    if restored:
                        msg = (
                            "info",
                            "已停止",
                            "已停止所有后台守护进程，并已将微信还原回桌面原位置。",
                        )
                    else:
                        msg = ("info", "已停止", "已停止所有微信 AI 自动回复后台守护进程。")
            except Exception as e:
                msg = ("error", "错误", f"停止失败: {e}")

            if self.is_monitoring:
                try:
                    self._signals.botActionFinished.emit(*msg)
                except RuntimeError:
                    pass

        threading.Thread(target=_worker, daemon=True).start()

    def restart_bot(self):
        self.start_bot()

    def _move_wechat_offscreen(self, hwnd, rect=None, is_iconic=None):
        """把微信窗口移入离屏隐形空间 (兼容最小化态：先 SW_RESTORE 恢复渲染再移动)。

        返回 (off_x, off_y, w, h) 表示最终的离屏坐标与尺寸。
        """
        if rect is None:
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
        if is_iconic is None:
            is_iconic = bool(user32.IsIconic(hwnd))

        if not is_iconic and not _is_rect_offscreen(rect):
            w = rect.right - rect.left
            h = rect.bottom - rect.top
            if w >= 400 and h >= 300:
                self.config_data["saved_window_rect"] = [
                    int(rect.left),
                    int(rect.top),
                    int(w),
                    int(h),
                ]
                self.save_config()
        elif is_iconic:
            norm_rect = get_wechat_normal_rect(hwnd)
            if norm_rect:
                self.config_data["saved_window_rect"] = norm_rect
                self.save_config()

        _, _, w, h = self._sanitize_window_rect(
            self.config_data.get("saved_window_rect")
        )
        off_x, off_y = _compute_offscreen_origin(w, h)

        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetWindowPos(hwnd, 0, off_x, off_y, w, h, 0x0040 | 0x0010)

        if is_iconic:
            # 最小化状态下 SW_RESTORE + SetWindowPos 会被 Qt5 异步还原流程打断，
            # 沉降一小段时间后复查一次，确保微信真的落入离屏隐形空间。
            time.sleep(0.06)
            chk = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(chk))
            if user32.IsIconic(hwnd) or not _is_rect_offscreen(chk):
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE 再来一次
                user32.SetWindowPos(hwnd, 0, off_x, off_y, w, h, 0x0040 | 0x0010)

        self._last_ui_offscreen = True
        self.homePage.btnHideWx.setText("召唤微信回桌面")
        self.homePage.btnHideWx.setIconName("view")
        return off_x, off_y, w, h

    def _restore_wechat_from_offscreen(self, bring_to_front: bool = False, update_ui: bool = True):
        """把处于离屏状态的微信还原回启动前的桌面位置。

        bring_to_front=False（停止守护 / 退出释放）：仅静默还原位置，不置顶不抢焦点。
        bring_to_front=True（召唤微信回桌面）：还原位置的同时置于所有窗口最顶层并激活。
        不在离屏状态时返回 None。
        """
        hwnd, _ = get_wechat_hwnd()
        if not hwnd:
            return None
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        if bool(user32.IsIconic(hwnd)) or not _is_rect_offscreen(rect):
            return None

        x, y, w, h = self._sanitize_window_rect(
            self.config_data.get("saved_window_rect")
        )

        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        if bring_to_front:
            # 召唤微信回桌面：还原位置 + 瞬时置顶 + 夺取焦点
            user32.SetWindowPos(hwnd, -1, x, y, w, h, 0x0040)  # HWND_TOPMOST | SWP_SHOWWINDOW
            user32.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0003)  # HWND_NOTOPMOST | SWP_NOSIZE | SWP_NOMOVE
            user32.SetForegroundWindow(hwnd)
            user32.BringWindowToTop(hwnd)
        else:
            # 停止守护 / 退出：仅释放回原位置，保留 SWP_NOACTIVATE 不抢当前焦点
            user32.SetWindowPos(hwnd, 0, x, y, w, h, 0x0040 | 0x0010)

        if update_ui:
            self._last_ui_offscreen = False
            self.homePage.btnHideWx.setText("隐藏微信至离屏")
            self.homePage.btnHideWx.setIconName("hide")
        return x, y, w, h

    def toggle_offscreen_wechat(self):
        try:
            hwnd, _ = get_wechat_hwnd()
            if not hwnd:
                self._toast_warning("提示", "未检测到微信窗口！请先登录打开微信。")
                return
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            is_iconic = bool(user32.IsIconic(hwnd))
            is_truly_offscreen = (not is_iconic) and _is_rect_offscreen(rect)

            if is_truly_offscreen:
                restored = self._restore_wechat_from_offscreen(
                    bring_to_front=True, update_ui=True
                )
                if restored:
                    x, y, w, h = restored
                    self._toast_success(
                        "已召回微信", f"已还原到桌面最前端 ({x}, {y})，尺寸 {w}x{h}"
                    )
                else:
                    self._toast_warning("提示", "未检测到处于离屏状态的微信窗口！")
            else:
                self._move_wechat_offscreen(hwnd, rect=rect, is_iconic=is_iconic)
                self._toast_success(
                    "已隐藏至离屏",
                    "微信已移入离屏隐形空间，桌面零占位，后台 AI 依然全速秒回！",
                )
        except Exception as e:
            self._alert_error("错误", f"切换离屏状态失败: {e}")

    def clear_logs(self):
        try:
            with self._log_lock:
                with open(LOG_FILE, "w", encoding="utf-8") as f:
                    f.write("")
                self.log_pos = 0
                self._log_gen += 1
            self.homePage.txtLog.clear()
        except Exception as e:
            self._alert_error("清空失败", f"无法清空日志文件（可能正被占用）: {e}")

    def open_log_file(self):
        if not os.path.exists(LOG_FILE):
            self._toast_info("提示", "暂无日志文件。")
            return
        try:
            os.startfile(LOG_FILE)
        except OSError:
            try:
                subprocess.Popen(["notepad.exe", LOG_FILE])
            except Exception as e:
                self._alert_error("错误", f"打开日志文件失败: {e}")
        except Exception as e:
            self._alert_error("错误", f"打开日志文件失败: {e}")

    def create_desktop_shortcut(self):
        try:
            shortcut_name = (
                "微信AI自动回复.lnk"
                if getattr(sys, "frozen", False)
                else "微信AI自动回复_开发版.lnk"
            )
            exe_path = ""
            if getattr(sys, "frozen", False):
                exe_path = sys.executable
            else:
                for cand in (
                    "微信AI自动回复.exe",
                    "微信AI回复(开发版).exe",
                    "微信AI控制中心.exe",
                ):
                    p = os.path.join(WORKSPACE_DIR, cand)
                    if os.path.exists(p):
                        exe_path = p
                        break

            gui_script = os.path.join(WORKSPACE_DIR, "wechat_bot_gui_dev.py")
            ico_path = self._resolve_icon_path()

            if exe_path:
                target = exe_path
                args = ""
                icon = f"{exe_path},0"
            else:
                py_exe = sys.executable
                pyw_exe = re.sub(
                    r"python\.exe$", "pythonw.exe", py_exe, flags=re.IGNORECASE
                )
                target = pyw_exe if os.path.exists(pyw_exe) else py_exe
                args = f'"{gui_script}"'
                icon = ico_path if ico_path else f"{target},0"

            created_via_com = False
            try:
                import win32com.client

                shell = win32com.client.Dispatch("WScript.Shell")
                desktop = shell.SpecialFolders("Desktop") or os.path.join(
                    os.path.expanduser("~"), "Desktop"
                )
                shortcut_path = os.path.join(desktop, shortcut_name)
                sc = shell.CreateShortcut(shortcut_path)
                sc.TargetPath = target
                sc.Arguments = args
                sc.WorkingDirectory = WORKSPACE_DIR
                sc.IconLocation = icon
                sc.Description = "微信 AI 自动回复 · 控制中心"
                sc.Save()
                created_via_com = True
            except Exception:
                pass

            if not created_via_com:
                vbs_args = '"' + args.replace('"', '""') + '"'
                vbs_content = (
                    'Set WshShell = CreateObject("WScript.Shell")\n'
                    'DesktopPath = WshShell.SpecialFolders("Desktop")\n'
                    f'Set oShortcut = WshShell.CreateShortcut(DesktopPath & "\\{shortcut_name}")\n'
                    f'oShortcut.TargetPath = "{target}"\n'
                    f"oShortcut.Arguments = {vbs_args}\n"
                    f'oShortcut.WorkingDirectory = "{WORKSPACE_DIR}"\n'
                    f'oShortcut.IconLocation = "{icon}"\n'
                    'oShortcut.Description = "微信 AI 自动回复 · 控制中心"\n'
                    "oShortcut.Save\n"
                )
                tmp_vbs = os.path.join(tempfile.gettempdir(), "_tmp_sc.vbs")
                with open(tmp_vbs, "w", encoding="gbk", errors="ignore") as f:
                    f.write(vbs_content)
                proc = subprocess.run(
                    ["cscript", "//nologo", tmp_vbs],
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    check=False,
                )
                if os.path.exists(tmp_vbs):
                    try:
                        os.remove(tmp_vbs)
                    except Exception:
                        pass
                if proc.returncode != 0:
                    raise RuntimeError(f"cscript 退出码: {proc.returncode}")

            self._toast_success(
                "快捷方式已创建",
                f"已在桌面生成：{shortcut_name}",
            )
        except Exception as e:
            self._alert_error("错误", f"创建快捷方式失败: {e}")

    # ------------------------------------------------------------------
    # Background monitor loop
    # ------------------------------------------------------------------
    def start_background_monitors(self):
        def monitor_loop():
            tick = 0
            while self.is_monitoring:
                wx_offscreen = False
                is_iconic = False
                try:
                    hwnd, ver = get_wechat_hwnd(force_refresh=(tick % 10 == 0))
                    if hwnd:
                        rect = wintypes.RECT()
                        user32.GetWindowRect(hwnd, ctypes.byref(rect))
                        is_iconic = bool(user32.IsIconic(hwnd))
                        wx_offscreen = (not is_iconic) and _is_rect_offscreen(rect)
                        wx_text = f"🟢 正常连接 (WeChat {ver}.x, HWND: {hwnd})"
                        wx_color = "#107c41"
                    else:
                        wx_text = "🔴 未检测到窗口 (请先登录打开微信)"
                        wx_color = "#d83b01"
                except Exception:
                    wx_text = "⚪ 检测中..."
                    wx_color = "#777777"

                try:
                    running, pid = self.is_bot_running()
                    if running:
                        if hwnd and is_iconic:
                            # AI 运行期间微信被最小化：暂缓抓图，明确告知恢复方式
                            bot_text = f"🟡 已暂停 (PID: {pid} · 微信已最小化)"
                            bot_color = "#c27803"
                        else:
                            bot_text = f"🟢 正在运行 (PID: {pid})"
                            bot_color = "#107c41"
                    else:
                        bot_text = "⚪ 未启动（请将左侧消息列表滑至顶层，防漏识别）"
                        bot_color = "#777777"
                except Exception:
                    bot_text = "⚪ 检测中..."
                    bot_color = "#777777"

                new_logs = ""
                log_gen = self._log_gen
                if os.path.exists(LOG_FILE):
                    try:
                        with self._log_lock:
                            log_gen = self._log_gen
                            file_size = os.path.getsize(LOG_FILE)
                            if file_size < self.log_pos:
                                self.log_pos = 0
                            if file_size > self.log_pos:
                                with open(LOG_FILE, "rb") as f:
                                    if file_size - self.log_pos > MAX_LOG_READ_BYTES:
                                        f.seek(file_size - MAX_LOG_READ_BYTES)
                                        f.readline()  # align to next full line boundary
                                    else:
                                        f.seek(self.log_pos)
                                    raw = f.read(MAX_LOG_READ_BYTES)
                                    end_pos = f.tell()
                                # 若 64KB 块切在 UTF-8 多字节字符（中文/Emoji）中间，回退末尾 1~3 个残缺字节
                                trim = 0
                                while raw and trim < 3:
                                    try:
                                        new_logs = raw.decode("utf-8")
                                        break
                                    except UnicodeDecodeError as ue:
                                        if ue.start >= len(raw) - 3:
                                            cut = len(raw) - ue.start
                                            raw = raw[:ue.start]
                                            trim += cut
                                        else:
                                            new_logs = raw.decode("utf-8", errors="ignore")
                                            break
                                else:
                                    new_logs = raw.decode("utf-8", errors="ignore")
                                self.log_pos = max(0, end_pos - trim)
                                new_logs = new_logs.replace("\r\n", "\n").replace("\r", "\n")
                    except Exception:
                        pass

                if not self.is_monitoring:
                    break
                try:
                    self._signals.monitorUpdated.emit(
                        wx_text, wx_color, bot_text, bot_color, new_logs, wx_offscreen, log_gen
                    )
                except Exception:
                    pass
                tick += 1
                time.sleep(1.5)

        threading.Thread(target=monitor_loop, daemon=True).start()

    def _apply_monitor_state(
        self,
        wx_text: str,
        wx_color: str,
        bot_text: str,
        bot_color: str,
        new_logs: str,
        wx_offscreen: bool,
        log_gen: int = 0,
    ):
        color_pairs = {
            "#107c41": ("#107c41", "#34d399"),
            "#d83b01": ("#d83b01", "#fb923c"),
            "#c27803": ("#b45309", "#fbbf24"),
            "#777777": ("#6b7280", "#9ca3af"),
        }

        wx_state = (wx_text, wx_color)
        if wx_state != self._last_ui_wx:
            self._last_ui_wx = wx_state
            wx_l, wx_d = color_pairs.get(wx_color, (wx_color, wx_color))
            self.homePage.lblWxStatus.setText(wx_text)
            self.homePage.lblWxStatus.setTextColor(wx_l, wx_d)

        bot_state = (bot_text, bot_color)
        if bot_state != self._last_ui_bot:
            self._last_ui_bot = bot_state
            bot_l, bot_d = color_pairs.get(bot_color, (bot_color, bot_color))
            self.homePage.lblBotStatus.setText(bot_text)
            self.homePage.lblBotStatus.setTextColor(bot_l, bot_d)
            # 悬停提示按当前状态同步（完整说明在 ToolTip 中，不占用单行卡片空间）
            try:
                if bot_color == "#777777" and bot_text.startswith("⚪ 未启动"):
                    self.homePage.lblBotStatus.setToolTip(
                        "启动前请将微信左侧消息列表滑至顶层，防止消息识别不到"
                    )
                elif bot_color == "#c27803":
                    self.homePage.lblBotStatus.setToolTip(
                        "微信已被最小化，AI 暂缓抓图回复；还原窗口或点击「隐藏微信至离屏」即可恢复。"
                    )
                else:
                    self.homePage.lblBotStatus.setToolTip("")
            except Exception:
                pass

        # 边沿触发：AI 运行期间微信刚被最小化时弹一次提示，持续最小化不重复弹窗
        is_paused_iconic = (bot_color == "#c27803")
        if is_paused_iconic and not self._last_bot_iconic_paused:
            try:
                self._toast_warning(
                    "自动回复已暂停",
                    "检测到微信在 AI 运行期间被最小化，还原窗口或点击「隐藏微信至离屏」即可恢复。",
                )
            except Exception:
                pass
        self._last_bot_iconic_paused = is_paused_iconic

        if wx_offscreen != self._last_ui_offscreen:
            self._last_ui_offscreen = wx_offscreen
            if wx_offscreen:
                self.homePage.btnHideWx.setText("召唤微信回桌面")
                self.homePage.btnHideWx.setIconName("view")
            else:
                self.homePage.btnHideWx.setText("隐藏微信至离屏")
                self.homePage.btnHideWx.setIconName("hide")

        if new_logs and log_gen == self._log_gen:
            txt = self.homePage.txtLog
            cursor = txt.textCursor()
            cursor.movePosition(QTextCursor.End)
            cursor.insertText(new_logs)
            if self.homePage.chkAutoScroll.isChecked():
                txt.moveCursor(QTextCursor.End)
                txt.ensureCursorVisible()


_GUI_MUTEX_HANDLE = None


def _acquire_gui_single_instance() -> bool:
    """基于工作目录哈希创建 Windows Named Mutex，防止双击多开多个控制中心并发写配置。"""
    global _GUI_MUTEX_HANDLE
    try:
        dir_hash = hashlib.md5(
            os.path.normcase(os.path.abspath(WORKSPACE_DIR)).encode("utf-8")
        ).hexdigest()[:12]
        mutex_name = f"Local\\WeChatBotGUI_PureQt_{dir_hash}"
        handle = _kernel32.CreateMutexW(None, False, mutex_name)
        if handle and ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            _kernel32.CloseHandle(handle)
            return False
        _GUI_MUTEX_HANDLE = handle
        return True
    except Exception:
        return True


if __name__ == "__main__":
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    theme_manager.init_auto_theme()
    if not _acquire_gui_single_instance():
        dlg = ConfirmDialog(
            "控制中心已在运行",
            "检测到当前目录的微信 AI 控制中心已经打开，请勿重复启动。",
            ok_text="我知道了",
            show_cancel=False,
        )
        dlg.exec()
        dlg.deleteLater()
        sys.exit(0)
    win = WeChatBotGUI()
    win.show()
    sys.exit(app.exec())
