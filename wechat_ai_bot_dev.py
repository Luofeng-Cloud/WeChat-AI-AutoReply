import os
import sys
import time
import json
import math
import re
import hashlib
import ctypes
from collections import OrderedDict
from ctypes import wintypes
import numpy as np
from PIL import Image, ImageGrab
import requests
import pyperclip
from rapidocr_onnxruntime import RapidOCR

try:
    import knowledge_base as kb_engine
except Exception:
    kb_engine = None

try:
    import media_vision as mv_engine
except Exception:
    mv_engine = None

# =============================================================================
# 0. WIN32 API DEFINITIONS & DESKTOP BINDING (Explicit 64-bit Win32 Prototypes)
# =============================================================================
user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
try:
    shcore = ctypes.WinDLL("shcore", use_last_error=True)
except Exception:
    shcore = None

# 显式声明 64 位安全的 Win32 函数签名，防止 HANDLE/HWND/HDC/HBITMAP 被截断为 32 位 c_int
user32.OpenDesktopW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
user32.OpenDesktopW.restype = wintypes.HANDLE
user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
user32.SetThreadDesktop.restype = wintypes.BOOL
user32.CloseDesktop.argtypes = [wintypes.HANDLE]
user32.CloseDesktop.restype = wintypes.BOOL
user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.GetWindowDC.argtypes = [wintypes.HWND]
user32.GetWindowDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.ReleaseDC.restype = ctypes.c_int
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindow.restype = wintypes.BOOL
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsIconic.restype = wintypes.BOOL
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowRect.restype = wintypes.BOOL
user32.GetWindowPlacement.argtypes = [wintypes.HWND, ctypes.c_void_p]
user32.GetWindowPlacement.restype = wintypes.BOOL
user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
user32.PrintWindow.restype = wintypes.BOOL
user32.GetForegroundWindow.argtypes = []
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
user32.AttachThreadInput.restype = wintypes.BOOL
user32.SetWindowPos.argtypes = [wintypes.HWND, ctypes.c_ssize_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.SetWindowPos.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.BringWindowToTop.argtypes = [wintypes.HWND]
user32.BringWindowToTop.restype = wintypes.BOOL
user32.SwitchToThisWindow.argtypes = [wintypes.HWND, wintypes.BOOL]
user32.SwitchToThisWindow.restype = None
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostMessageW.restype = wintypes.BOOL
user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t]
user32.keybd_event.restype = None
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetSystemMetrics.restype = ctypes.c_int
try:
    user32.GetDpiForWindow.argtypes = [wintypes.HWND]
    user32.GetDpiForWindow.restype = wintypes.UINT
except AttributeError:
    pass

gdi32.GetDeviceCaps.argtypes = [wintypes.HDC, ctypes.c_int]
gdi32.GetDeviceCaps.restype = ctypes.c_int
gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
gdi32.GetDIBits.restype = ctypes.c_int
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteObject.restype = wintypes.BOOL
gdi32.DeleteDC.argtypes = [wintypes.HDC]
gdi32.DeleteDC.restype = wintypes.BOOL

kernel32.GetCurrentThreadId.argtypes = []
kernel32.GetCurrentThreadId.restype = wintypes.DWORD
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE

try:
    if shcore is not None:
        shcore.SetProcessDpiAwareness(2) # Per-monitor DPI aware
    else:
        user32.SetProcessDPIAware()
except Exception:
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass

def ensure_default_desktop():
    try:
        h_desk = user32.OpenDesktopW("Default", 0, False, 0x01FF)
        if h_desk:
            user32.SetThreadDesktop(h_desk)
            user32.CloseDesktop(h_desk)
    except Exception:
        pass

ensure_default_desktop()

# =============================================================================
# 1. CONSTANTS & SYSTEM PATHS
# =============================================================================
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_FILE = os.path.join(BASE_DIR, "wechat_config_dev.json")
PID_FILE = os.path.join(BASE_DIR, "wechat_bot_dev.pid")
LOG_FILE = os.path.join(BASE_DIR, "wechat_bot_dev.log")

try:
    if sys.stdout:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if sys.stderr:
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

LOG_MAX_BYTES = 5 * 1024 * 1024  # 单日志文件上限 5MB
LOG_BACKUP_COUNT = 3
_LOG_ROTATE_CHECK_CNT = 0

def _rotate_log_if_needed():
    global _LOG_ROTATE_CHECK_CNT
    _LOG_ROTATE_CHECK_CNT += 1
    if _LOG_ROTATE_CHECK_CNT % 50 != 1:
        return
    try:
        if not os.path.exists(LOG_FILE) or os.path.getsize(LOG_FILE) < LOG_MAX_BYTES:
            return
        for idx in range(LOG_BACKUP_COUNT, 0, -1):
            src = LOG_FILE if idx == 1 else f"{LOG_FILE}.{idx - 1}"
            dst = f"{LOG_FILE}.{idx}"
            if os.path.exists(src):
                try:
                    os.replace(src, dst)
                except Exception:
                    pass
    except Exception:
        pass

def log(msg):
    timestamp = time.strftime("[%Y-%m-%d %H:%M:%S]")
    line = f"{timestamp} {msg}"
    try:
        print(line, flush=True)
    except Exception:
        try:
            print(line.encode("gbk", errors="ignore").decode("gbk"), flush=True)
        except Exception:
            pass
    try:
        _rotate_log_if_needed()
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass

def init_ocr():
    models_dir = os.path.join(BASE_DIR, "models")
    if not os.path.exists(models_dir):
        models_dir = os.path.join(BASE_DIR, "_internal", "models")
    
    det_model = os.path.join(models_dir, "ch_PP-OCRv4_det_infer.onnx")
    cls_model = os.path.join(models_dir, "ch_ppocr_mobile_v2.0_cls_infer.onnx")
    rec_model = os.path.join(models_dir, "ch_PP-OCRv4_rec_infer.onnx")
    
    if os.path.exists(det_model) and os.path.exists(rec_model):
        try:
            return RapidOCR(det_model_path=det_model, cls_model_path=cls_model, rec_model_path=rec_model)
        except Exception:
            pass
    return RapidOCR()

# Initialize local neural network OCR engine
ocr_engine = init_ocr()

# =============================================================================
# 2. CONFIGURATION & STATE MANAGEMENT
# =============================================================================
_STATE_CACHE_MAX = 200
LAST_PROCESSED_SIGNATURE = OrderedDict()
API_CONVERSATION_HISTORY = OrderedDict()
LAST_CLICKED_CANDIDATE_TIME = OrderedDict()
SEND_FAIL_RETRY = {}
GEN_FAIL_RETRY = {}
VOICE_CONVERTED_CACHE = {}
_LAST_GEN_ERROR_KIND = None
_LAST_NO_KEY_LOG_TS = 0.0
LAST_CHAT_HASH = None
LAST_SIDEBAR_HASH = None
LAST_HEADER_HASH = None
LAST_FULL_SCAN_TIME = 0
LAST_LAYOUT_KEY = None
LAST_HEADER_OCR = None
LAST_SIDEBAR_OCR = None
LAST_CHAT_OCR = None
_LAST_CALIBRATED_LOG_KEY = None
# 微信被最小化时的“暂停监听”边沿标记（只用于避免重复刷日志）
_WECHAT_ICONIC_PAUSED = False

def _lru_set(od, key, val, max_size=_STATE_CACHE_MAX):
    """有界 LRU 字典写入，防止长时挂机内存无限增长"""
    if isinstance(od, OrderedDict):
        od[key] = val
        od.move_to_end(key)
        while len(od) > max_size:
            od.popitem(last=False)
    else:
        od[key] = val

def reset_scan_caches(chat_only=False):
    """重置分轨像素哨兵与 ROI OCR 缓存，确保切窗或语音转写后下周期必触发新鲜识别"""
    global LAST_CHAT_HASH, LAST_SIDEBAR_HASH, LAST_HEADER_HASH, LAST_FULL_SCAN_TIME
    global LAST_HEADER_OCR, LAST_SIDEBAR_OCR, LAST_CHAT_OCR
    LAST_CHAT_HASH = None
    LAST_CHAT_OCR = None
    LAST_FULL_SCAN_TIME = 0
    if not chat_only:
        LAST_SIDEBAR_HASH = None
        LAST_HEADER_HASH = None
        LAST_SIDEBAR_OCR = None
        LAST_HEADER_OCR = None

_LAST_GOOD_CONFIG = None
_LAST_CONFIG_SIG = None
_LAST_CONFIG_API_KEY = ""

def load_config():
    global _LAST_GOOD_CONFIG, _LAST_CONFIG_SIG, _LAST_CONFIG_API_KEY
    if os.path.exists(CONFIG_FILE):
        try:
            st = os.stat(CONFIG_FILE)
            cur_sig = (st.st_mtime_ns, st.st_size)
        except OSError:
            cur_sig = None

        if cur_sig is not None and cur_sig == _LAST_CONFIG_SIG and _LAST_GOOD_CONFIG is not None:
            return _LAST_GOOD_CONFIG

        for attempt in range(3):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    oa = loaded.get("openai_api") if isinstance(loaded.get("openai_api"), dict) else {}
                    new_key = str(oa.get("api_key") or loaded.get("api_key") or "").strip()
                    # 用户热补填或更换 API Key 时立即清除生成失败冷却，恢复未回消息响应
                    if new_key and new_key != _LAST_CONFIG_API_KEY:
                        GEN_FAIL_RETRY.clear()
                    _LAST_CONFIG_API_KEY = new_key
                    _LAST_GOOD_CONFIG = loaded
                    try:
                        st_after = os.stat(CONFIG_FILE)
                        _LAST_CONFIG_SIG = (st_after.st_mtime_ns, st_after.st_size)
                    except OSError:
                        _LAST_CONFIG_SIG = cur_sig
                    return loaded
                break
            except Exception:
                if attempt < 2:
                    time.sleep(0.03 * (attempt + 1))
        if _LAST_GOOD_CONFIG is not None:
            return _LAST_GOOD_CONFIG
    return {
        "whitelist_mode": True,
        "whitelist": ["好友备注A", "好友备注B"],
        "blacklist": ["文件传输助手", "微信团队", "订阅号", "公众号", "服务号"],
        "ai_engine": "openai_api",
        "openai_api": {
            "api_key": "",
            "api_base": "https://api.xiaomimimo.com/v1",
            "model": "mimo-v2.6-flash",
            "temperature": 0.7
        },
        "system_prompt": "你现在是微信账号的主人（真实本人）。请以我（主人本人）的第一人称、自然口语、亲切随和的日常语气直接回复微信好友的消息。就像我本人在用手机打字聊天一样自然。严禁透露任何AI、机器人或助理身份，严禁使用客套机械的客服腔，严禁输出任何解释或markdown格式，直接输出我回复的那句话。",
        "reply_delay_seconds": 0.0,
        "check_interval_seconds": 0.8,
        "ignored_keywords": ["按住鼠标", "语音输入文字", "按住说话", "按Enter发送", "发送(S)"],
        "friend_personas": {}
    }

_CFG_WARNED = set()

def cfg_float(dct, key, default):
    """健壮读取非负有限数字配置项：非法/NaN/Inf/负数/缺失时回退默认值，每个键只告警一次防刷屏"""
    try:
        raw = dct.get(key, default)
        if raw is None or isinstance(raw, bool):
            raise ValueError("invalid type")
        val = float(raw)
        if not math.isfinite(val) or val < 0.0:
            raise ValueError("out of range")
        return val
    except Exception:
        if key not in _CFG_WARNED:
            _CFG_WARNED.add(key)
            log(f"⚠️ [配置项无效] {key} 不是合法非负数字，已回退默认值 {default}")
        return float(default)

# =============================================================================
# 3. DPI & PHYSICAL LAYOUT ENGINE (WINDOW-SIZE INVARIANT)
# =============================================================================
def get_dpi_scale():
    hdc = None
    try:
        hdc = user32.GetDC(None)
        if not hdc:
            return 1.0
        log_w = gdi32.GetDeviceCaps(hdc, 8)  # HORZRES
        phys_w = gdi32.GetDeviceCaps(hdc, 118) # DESKTOPHORZRES
        scale = phys_w / float(log_w) if log_w else 1.0
        return scale if scale > 0 else 1.0
    except Exception:
        return 1.0
    finally:
        if hdc:
            try:
                user32.ReleaseDC(None, hdc)
            except Exception:
                pass

def get_window_dpi_scale(hwnd=None):
    """优先获取目标窗口所在显示器的实时 DPI 缩放比例（支持多屏异 DPI），失败回退主屏 DPI"""
    if hwnd:
        try:
            dpi = int(user32.GetDpiForWindow(hwnd) or 0)
            if dpi >= 96:
                return max(1.0, min(3.0, dpi / 96.0))
        except Exception:
            pass
    try:
        return max(1.0, min(3.0, float(get_dpi_scale() or 1.0)))
    except Exception:
        return 1.0

def _find_vertical_divider_peaks(arr_rgb, x_min, x_max, y_min, y_max, fallback_x, cluster_gap=14):
    """基于垂直连续灰度边缘投影与四分位距(IQR)抗干扰聚类，精准定位竖向分割线候选峰（兼容浅色/极低对比度深色主题与高亮绿条）"""
    H, W = arr_rgb.shape[:2]
    x_min = max(2, int(x_min))
    x_max = min(W - 3, int(x_max))
    y_min = max(0, int(y_min))
    y_max = min(H, int(y_max))
    if x_max - x_min < 8 or y_max - y_min < 60:
        return []

    step_y = 4 if (y_max - y_min) >= 320 else 2
    sub = arr_rgb[y_min:y_max:step_y, x_min - 1:x_max + 2]
    g = (
        sub[:, :, 0].astype(np.int16) * 3
        + sub[:, :, 1].astype(np.int16) * 6
        + sub[:, :, 2].astype(np.int16) * 1
    ) // 10
    center = g[:, 1:-1]
    left_diff = np.abs(center - g[:, :-2])
    right_diff = np.abs(g[:, 2:] - center)
    step_diff = np.abs(g[:, 2:] - g[:, :-2])
    edge = np.maximum(np.maximum(left_diff, right_diff), step_diff)
    cont4 = np.mean(edge >= 4, axis=0)
    cont2 = np.mean(edge >= 2, axis=0)
    col_iqr = np.percentile(center, 80, axis=0) - np.percentile(center, 20, axis=0)
    col_std = np.std(center, axis=0)
    mean_edge = np.mean(edge, axis=0)

    valid1 = (cont4 >= 0.72) & (col_iqr <= 20.0)
    if np.any(valid1):
        valid = valid1
        continuity = cont4
    else:
        valid2 = (cont2 >= 0.88) & (col_iqr <= 10.0)
        if not np.any(valid2):
            return []
        valid = valid2
        continuity = cont2

    xs = np.arange(x_min, x_max + 1, dtype=np.float32)
    scores = (
        continuity * 100.0
        - col_iqr * 0.5
        - col_std * 0.15
        + np.minimum(mean_edge, 24.0) * 0.35
        - np.abs(xs - float(fallback_x)) / float(max(1, W)) * 4.0
    )

    valid_idx = np.where(valid)[0]
    clusters = []
    curr = [int(valid_idx[0])]
    for idx in valid_idx[1:]:
        idx = int(idx)
        if idx - curr[-1] <= cluster_gap:
            curr.append(idx)
        else:
            clusters.append(curr)
            curr = [idx]
    clusters.append(curr)

    peaks = []
    for cl in clusters:
        best_idx = max(cl, key=lambda i: float(scores[i]))
        best_score = float(scores[best_idx])
        # 若紧邻右侧 1~2px 同属高连续边界且背景方差明显更小（远离列表文字/绿条干扰），优先落到干净右侧边沿
        for j in (best_idx + 1, best_idx + 2):
            if j in cl and continuity[j] >= max(0.88, continuity[best_idx] - 0.04):
                if col_std[j] < col_std[best_idx] * 0.5 and col_std[best_idx] > 8.0:
                    best_idx = j
                    break

        best_x = int(x_min + best_idx)
        l1, l2 = max(0, best_x - 12), max(1, best_x - 3)
        r1, r2 = min(W - 1, best_x + 4), min(W, best_x + 13)
        if l2 > l1 and r2 > r1:
            sub_l = arr_rgb[y_min:y_max:step_y, l1:l2]
            sub_r = arr_rgb[y_min:y_max:step_y, r1:r2]
            gl = (sub_l[:, :, 0].astype(np.int16) * 3 + sub_l[:, :, 1].astype(np.int16) * 6 + sub_l[:, :, 2].astype(np.int16) * 1) // 10
            gr = (sub_r[:, :, 0].astype(np.int16) * 3 + sub_r[:, :, 1].astype(np.int16) * 6 + sub_r[:, :, 2].astype(np.int16) * 1) // 10
            bg_diff = float(abs(float(np.median(gl)) - float(np.median(gr))))
        else:
            bg_diff = 0.0

        peaks.append({
            "x": best_x,
            "score": best_score,
            "cont": float(continuity[best_idx]),
            "bg_diff": bg_diff,
        })

    peaks.sort(key=lambda p: p["x"])
    return peaks

def _find_vertical_divider(arr_rgb, x_min, x_max, y_min, y_max, fallback_x):
    """基于垂直连续灰度边缘投影精准定位 1px 竖向分割线（兼容浅色/深色主题与步进色块边界）"""
    peaks = _find_vertical_divider_peaks(arr_rgb, x_min, x_max, y_min, y_max, fallback_x)
    if not peaks:
        return None
    return int(max(peaks, key=lambda p: p["score"])["x"])

def _find_horizontal_divider_peaks(arr_rgb, x_min, x_max, y_min, y_max, fallback_y, cluster_gap=12):
    """基于水平连续灰度边缘投影与四分位距(IQR)抗干扰聚类，精准定位横向分割线候选峰（按 y 升序返回）"""
    H, W = arr_rgb.shape[:2]
    x_min = max(0, int(x_min))
    x_max = min(W, int(x_max))
    y_min = max(2, int(y_min))
    y_max = min(H - 3, int(y_max))
    if x_max - x_min < 80 or y_max - y_min < 8:
        return []

    step_x = 4 if (x_max - x_min) >= 320 else 2
    sub = arr_rgb[y_min - 1:y_max + 2, x_min:x_max:step_x]
    g = (
        sub[:, :, 0].astype(np.int16) * 3
        + sub[:, :, 1].astype(np.int16) * 6
        + sub[:, :, 2].astype(np.int16) * 1
    ) // 10
    center = g[1:-1, :]
    top_diff = np.abs(center - g[:-2, :])
    bot_diff = np.abs(g[2:, :] - center)
    step_diff = np.abs(g[2:, :] - g[:-2, :])
    edge = np.maximum(np.maximum(top_diff, bot_diff), step_diff)
    cont4 = np.mean(edge >= 4, axis=1)
    cont2 = np.mean(edge >= 2, axis=1)
    row_iqr = np.percentile(center, 80, axis=1) - np.percentile(center, 20, axis=1)
    row_std = np.std(center, axis=1)
    mean_edge = np.mean(edge, axis=1)

    valid1 = (cont4 >= 0.72) & (row_iqr <= 16.0)
    if np.any(valid1):
        valid = valid1
        continuity = cont4
    else:
        valid2 = (cont2 >= 0.90) & (row_iqr <= 8.0)
        if not np.any(valid2):
            return []
        valid = valid2
        continuity = cont2

    ys = np.arange(y_min, y_max + 1, dtype=np.float32)
    scores = (
        continuity * 100.0
        - row_iqr * 0.5
        - row_std * 0.15
        + np.minimum(mean_edge, 24.0) * 0.35
        - np.abs(ys - float(fallback_y)) / float(max(1, H)) * 4.0
    )

    valid_idx = np.where(valid)[0]
    clusters = []
    curr = [int(valid_idx[0])]
    for idx in valid_idx[1:]:
        idx = int(idx)
        if idx - curr[-1] <= cluster_gap:
            curr.append(idx)
        else:
            clusters.append(curr)
            curr = [idx]
    clusters.append(curr)

    peaks = []
    for cl in clusters:
        best_idx = max(cl, key=lambda i: float(scores[i]))
        best_score = float(scores[best_idx])
        best_y = int(y_min + best_idx)

        t1, t2 = max(0, best_y - 10), max(1, best_y - 3)
        b1, b2 = min(H - 1, best_y + 4), min(H, best_y + 11)
        if t2 > t1 and b2 > b1:
            sub_t = arr_rgb[t1:t2, x_min:x_max:step_x]
            sub_b = arr_rgb[b1:b2, x_min:x_max:step_x]
            gt = (sub_t[:, :, 0].astype(np.int16) * 3 + sub_t[:, :, 1].astype(np.int16) * 6 + sub_t[:, :, 2].astype(np.int16) * 1) // 10
            gb = (sub_b[:, :, 0].astype(np.int16) * 3 + sub_b[:, :, 1].astype(np.int16) * 6 + sub_b[:, :, 2].astype(np.int16) * 1) // 10
            bg_diff = float(abs(float(np.median(gt)) - float(np.median(gb))))
        else:
            bg_diff = 0.0

        peaks.append({
            "y": best_y,
            "score": best_score,
            "cont": float(continuity[best_idx]),
            "bg_diff": bg_diff,
        })

    peaks.sort(key=lambda p: p["y"])
    return peaks

def _find_horizontal_divider(arr_rgb, x_min, x_max, y_min, y_max, fallback_y):
    """基于水平连续灰度边缘投影精准定位 1px 横向分割线（兼容浅色/深色主题与高分屏）"""
    peaks = _find_horizontal_divider_peaks(arr_rgb, x_min, x_max, y_min, y_max, fallback_y)
    if not peaks:
        return None
    return int(max(peaks, key=lambda p: p["score"])["y"])

def detect_wechat_dividers(arr_rgb, base_layout, scale=None):
    """
    微信视觉分割线自动校准引擎（纯 NumPy，<3ms，零新增依赖）：
    自动定位 sidebar_w / chat_start_x / titlebar_h / header_h / input_h 真实像素位置，
    通杀深色/浅色主题、微信 3.9/4.0 布局、任意 DPI (100%~250%+) 与左栏超宽自由拉伸。
    """
    global _LAST_CALIBRATED_LOG_KEY
    if arr_rgb is None or not isinstance(arr_rgb, np.ndarray) or arr_rgb.ndim != 3:
        return base_layout
    H, W = arr_rgb.shape[:2]
    if W < 420 or H < 360 or W != base_layout["total_w_px"] or H != base_layout["total_h_px"]:
        return base_layout

    sidebar_w = int(base_layout["sidebar_w"])
    chat_start_x = int(base_layout["chat_start_x"])
    titlebar_h = int(base_layout.get("titlebar_h", 0) or 0)
    header_h = int(base_layout["header_h"])
    input_h = int(base_layout["input_h"])
    calibrated_fields = []

    has_scale = (scale is not None)
    try:
        scale_val = float(scale) if has_scale else 0.0
    except Exception:
        scale_val = 0.0
    valid_scale = (0.8 <= scale_val <= 3.5)

    # 1. 优先校准最左功能图标栏与会话列表竖向分割线 (sidebar_w：仅随 DPI 缩放，不随拖拽变宽)
    if valid_scale:
        sb_x_min = max(30, int(34 * scale_val))
        sb_x_max = min(int(0.25 * W), max(120, int(92 * scale_val)))
    else:
        sb_x_min = max(30, int(0.02 * W))
        sb_x_max = min(int(0.22 * W), max(180, int(0.16 * W)))

    det_sidebar_w = _find_vertical_divider(
        arr_rgb,
        x_min=sb_x_min,
        x_max=sb_x_max,
        y_min=int(0.10 * H),
        y_max=int(0.92 * H),
        fallback_x=sidebar_w,
    )
    sidebar_hit = False
    if det_sidebar_w is not None and 30 <= det_sidebar_w <= int(0.25 * W):
        sidebar_w = det_sidebar_w
        sidebar_hit = True
        calibrated_fields.append("sidebar_w")

    if valid_scale:
        scale_eff = scale_val
    elif sidebar_hit:
        scale_eff = max(1.0, min(3.0, float(sidebar_w) / 56.0))
    else:
        scale_eff = max(1.0, min(2.5, float(H) / 800.0))

    # 2. 校准会话列表与聊天区竖向分割线 (chat_start_x：彻底解除 0.52*W 硬上限，支持左栏超宽拖拽至 75% 及带鱼屏极窄左栏)
    cs_x_min = sidebar_w + max(120, int(115 * scale_eff))
    cs_x_max = min(W - max(140, int(0.16 * W)), int(0.75 * W))
    v_peaks = _find_vertical_divider_peaks(
        arr_rgb,
        x_min=cs_x_min,
        x_max=cs_x_max,
        y_min=int(0.08 * H),
        y_max=int(0.92 * H),
        fallback_x=chat_start_x,
    )
    det_chat_x = None
    if v_peaks:
        if len(v_peaks) == 1:
            det_chat_x = v_peaks[0]["x"]
        else:
            # 多峰时（如右侧打开聊天信息抽屉）校验顶部区间 [0.06H..0.22H] 连续性并优先靠左真实分割线
            y_t1, y_t2 = max(2, int(0.06 * H)), min(H - 2, int(0.22 * H))
            step_ty = 2
            best_cand = None
            best_rank = -1e9
            for p in v_peaks:
                px = p["x"]
                sub_t = arr_rgb[y_t1:y_t2:step_ty, max(0, px - 1):min(W, px + 2)]
                top_cont = 0.0
                if sub_t.shape[1] >= 3 and sub_t.shape[0] >= 8:
                    gt = (sub_t[:, :, 0].astype(np.int16) * 3 + sub_t[:, :, 1].astype(np.int16) * 6 + sub_t[:, :, 2].astype(np.int16) * 1) // 10
                    et = np.maximum(np.maximum(np.abs(gt[:, 1:-1] - gt[:, :-2]), np.abs(gt[:, 2:] - gt[:, 1:-1])), np.abs(gt[:, 2:] - gt[:, :-2]))
                    top_cont = float(np.mean(et >= 2))
                rank = p["score"] + (15.0 if p["bg_diff"] >= 3.0 else 0.0) + top_cont * 30.0
                if rank > best_rank:
                    best_rank = rank
                    best_cand = px
            det_chat_x = best_cand

    if det_chat_x is not None and (sidebar_w + 90) <= det_chat_x <= (W - max(140, int(0.16 * W))):
        chat_start_x = int(det_chat_x)
        calibrated_fields.append("chat_start_x")

    # 补查 sidebar_w（仅当 Step 1 未命中且 Step 2 已确认 chat_start_x 时在更窄区间复探）
    if not sidebar_hit:
        det_sb_fb = _find_vertical_divider(
            arr_rgb,
            x_min=max(30, int(0.02 * W)),
            x_max=min(chat_start_x - 100, max(180, int(0.20 * W))),
            y_min=int(0.10 * H),
            y_max=int(0.92 * H),
            fallback_x=sidebar_w,
        )
        if det_sb_fb is not None and 30 <= det_sb_fb <= (chat_start_x - 90):
            sidebar_w = det_sb_fb
            calibrated_fields.append("sidebar_w")
            if not valid_scale:
                scale_eff = max(1.0, min(3.0, float(sidebar_w) / 56.0))

    # 3. 校准顶栏标题与聊天气泡区横向分割线 (兼容微信 3.9 单横线与微信 4.0 顶部双横线)
    right_x1 = min(W - 30, chat_start_x + 20)
    right_x2 = max(right_x1 + 30, W - 20)
    hdr_y_min = max(24, int(0.025 * H))
    hdr_y_max = min(int(0.24 * H), max(220, int(135 * scale_eff)))
    h_peaks = _find_horizontal_divider_peaks(
        arr_rgb,
        x_min=right_x1,
        x_max=right_x2,
        y_min=hdr_y_min,
        y_max=hdr_y_max,
        fallback_y=header_h,
    )
    valid_h = [p for p in h_peaks if 36 <= p["y"] <= int(0.22 * H)]
    if len(valid_h) == 1:
        header_h = valid_h[0]["y"]
        titlebar_h = 0
        calibrated_fields.append("header_h")
    elif len(valid_h) >= 2:
        p_top = valid_h[0]
        min_gap = max(28, int(25 * scale_eff))
        max_hdr_y = min(int(0.22 * H), max(220, int(125 * scale_eff)))
        lower = [p for p in valid_h[1:] if (p["y"] - p_top["y"]) >= min_gap and p["y"] <= max_hdr_y]
        if lower and (p_top["y"] <= int(48 * scale_eff) or p_top["bg_diff"] >= 6.0):
            # 微信 4.0 顶部控制条底边 + 真正聊天顶栏分隔线
            thin_high = [p for p in lower if p["cont"] >= 0.80 and p["bg_diff"] <= 8.0]
            if thin_high:
                chosen = max(thin_high, key=lambda p: p["score"])
            else:
                high_cont = [p for p in lower if p["cont"] >= 0.80]
                chosen = max(high_cont or lower, key=lambda p: p["score"])
            titlebar_h = p_top["y"]
            header_h = chosen["y"]
            calibrated_fields.append("header_h")
        else:
            min_single_y = int(44 * scale_eff)
            cands = [p for p in valid_h if p["y"] >= min_single_y] or valid_h
            header_h = max(cands, key=lambda p: p["score"])["y"]
            titlebar_h = 0
            calibrated_fields.append("header_h")

    # 4. 校准聊天气泡区与底部输入框横向分割线 (放宽上下拖拽区间，并避开最底部窗口边线)
    det_input_y = _find_horizontal_divider(
        arr_rgb,
        x_min=right_x1,
        x_max=right_x2,
        y_min=max(header_h + 110, int(0.35 * H)),
        y_max=H - max(60, int(0.06 * H)),
        fallback_y=H - input_h,
    )
    if det_input_y is not None:
        cand_input_h = H - det_input_y
        if max(60, int(0.06 * H)) <= cand_input_h <= int(0.60 * H) and (header_h + cand_input_h) < (H - 110):
            input_h = cand_input_h
            calibrated_fields.append("input_h")

    # 最终几何一致性护栏
    if not (sidebar_w < chat_start_x - 90 and chat_start_x < W - max(135, int(0.15 * W)) and (header_h + input_h) < H - 110):
        return base_layout

    result = {
        "sidebar_w": sidebar_w,
        "chat_start_x": chat_start_x,
        "titlebar_h": titlebar_h,
        "header_h": header_h,
        "input_h": input_h,
        "total_w_px": W,
        "total_h_px": H,
    }

    # 仅在首次检测到显著校准偏移 (>15px) 时记录一次诊断日志，避免刷屏
    if calibrated_fields:
        shifted = (
            abs(chat_start_x - base_layout["chat_start_x"]) > 15
            or abs(input_h - base_layout["input_h"]) > 15
            or abs(header_h - base_layout["header_h"]) > 15
            or abs(sidebar_w - base_layout["sidebar_w"]) > 15
        )
        log_key = (W, H, sidebar_w, chat_start_x, titlebar_h, header_h, input_h)
        if shifted and log_key != _LAST_CALIBRATED_LOG_KEY:
            _LAST_CALIBRATED_LOG_KEY = log_key
            log(
                f"📐 [分割线自动校准] {W}x{H} -> "
                f"sidebar_w={sidebar_w}, chat_start_x={chat_start_x}, "
                f"titlebar_h={titlebar_h}, header_h={header_h}, input_h={input_h} "
                f"(命中: {','.join(calibrated_fields)})"
            )
    return result

def compute_wechat_layout(W, H, img=None, scale=None):
    """
    基于微信 PC 客户端原生物理布局结构计算关键区域：
    - 默认按窗口比例计算基线布局（100% 向后兼容）；
    - 当传入窗口图像/数组 img 时，自动叠加上视觉分割线精准校准并在任意异常下无缝兜底回退。
    """
    sidebar_w = max(55, int(0.055 * W))
    chat_start_x = max(320, int(0.285 * W))
    header_h = max(85, int(0.110 * H))
    input_h = min(220, max(140, int(0.160 * H)))
    
    base_layout = {
        "sidebar_w": sidebar_w,
        "chat_start_x": chat_start_x,
        "titlebar_h": 0,
        "header_h": header_h,
        "input_h": input_h,
        "total_w_px": W,
        "total_h_px": H
    }
    if img is None:
        return base_layout
    try:
        arr_rgb = img if isinstance(img, np.ndarray) else np.asarray(img)
        return detect_wechat_dividers(arr_rgb, base_layout, scale=scale)
    except Exception:
        return base_layout

def get_wechat_roi_boxes(layout):
    """基于当前 layout 生成顶栏、左侧会话列表、右侧聊天区三个精准 ROI 裁切框 (x1, y1, x2, y2)"""
    W = int(layout["total_w_px"])
    H = int(layout["total_h_px"])
    sidebar_w = int(layout["sidebar_w"])
    chat_start_x = int(layout["chat_start_x"])
    titlebar_h = int(layout.get("titlebar_h", 0) or 0)
    header_h = int(layout["header_h"])
    input_h = int(layout["input_h"])

    hdr_y1 = max(0, titlebar_h + 2) if (0 < titlebar_h < header_h - 20) else 0
    header_box = (
        min(W - 8, chat_start_x + 4),
        hdr_y1,
        min(W, chat_start_x + int(0.80 * (W - chat_start_x))),
        min(H, header_h + 4),
    )
    sidebar_box = (
        max(0, sidebar_w + 2),
        max(0, header_h - 4),
        min(W, max(sidebar_w + 20, chat_start_x - 2)),
        min(H, max(header_h + 20, H - 10)),
    )
    chat_box = (
        max(0, chat_start_x + 5),
        max(0, header_h + 5),
        min(W, max(chat_start_x + 25, W - 5)),
        min(H, max(header_h + 30, H - int(input_h * 0.70) + 10)),
    )
    return {
        "header": header_box,
        "sidebar": sidebar_box,
        "chat": chat_box,
    }

def ocr_crop_roi(img, crop_box, max_w=None, engine=None):
    """
    局部 ROI 精准裁剪 OCR，并将识别框自动回投至整窗物理像素坐标系：
    - 宽度不超过 max_w（或 max_w=None）时保持 100% 原始分辨率识别，保留短词与语音时长细节；
    - 超宽时仅轻度等比缩放到 max_w，兼顾速度与精度。
    """
    if img is None or not crop_box:
        return []
    W, H = img.size
    x1 = max(0, min(W, int(crop_box[0])))
    y1 = max(0, min(H, int(crop_box[1])))
    x2 = max(0, min(W, int(crop_box[2])))
    y2 = max(0, min(H, int(crop_box[3])))
    if x2 - x1 < 8 or y2 - y1 < 8:
        return []

    roi = img.crop((x1, y1, x2, y2))
    rw, rh = roi.size
    ratio = 1.0
    if max_w and rw > int(max_w):
        ratio = float(max_w) / float(rw)
        roi_in = roi.resize((int(max_w), max(1, int(rh * ratio))), Image.Resampling.BILINEAR)
    else:
        roi_in = roi

    runner = engine if engine is not None else ocr_engine
    res_raw, _ = runner(roi_in)
    mapped = []
    for b, txt, sc in (res_raw or []):
        mapped_box = [[pt[0] / ratio + x1, pt[1] / ratio + y1] for pt in b]
        mapped.append((mapped_box, txt, sc))
    return mapped

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_ssize_t)
user32.EnumWindows.argtypes = [WNDENUMPROC, ctypes.c_ssize_t]
user32.EnumWindows.restype = wintypes.BOOL

_WECHAT_PROC_NAMES = {"wechat.exe", "weixin.exe"}

def _get_hwnd_process_name(hwnd):
    """通过 Win32 原生 API 获取窗口所属进程文件名（小写），失败返回空串"""
    h_proc = None
    try:
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return ""
        # PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        h_proc = kernel32.OpenProcess(0x1000, False, pid.value)
        if not h_proc:
            return ""
        buf_len = wintypes.DWORD(512)
        buf = ctypes.create_unicode_buffer(buf_len.value)
        if kernel32.QueryFullProcessImageNameW(h_proc, 0, buf, ctypes.byref(buf_len)):
            return os.path.basename(buf.value).lower()
    except Exception:
        pass
    finally:
        if h_proc:
            try:
                kernel32.CloseHandle(h_proc)
            except Exception:
                pass
    return ""

class WINDOWPLACEMENT(ctypes.Structure):
    """Win32 WINDOWPLACEMENT 结构体 (用于读取窗口正常放置位置与尺寸)。"""
    _fields_ = [
        ("length", wintypes.UINT),
        ("flags", wintypes.UINT),
        ("showCmd", wintypes.UINT),
        ("ptMinPosition", wintypes.POINT),
        ("ptMaxPosition", wintypes.POINT),
        ("rcNormalPosition", wintypes.RECT),
    ]


def _get_window_effective_size(hwnd):
    """获取窗口有效尺寸：最小化时 GetWindowRect 只返回 157x25 占位矩形，回退到正常放置尺寸。"""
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


def get_wechat_hwnd():
    ensure_default_desktop()
    candidates = []
    def enum_proc(hwnd, lp):
        class_buff = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, class_buff, 256)
        c = class_buff.value
        is_wx_v4 = "Qt51514QWindowIcon" in c
        is_wx_v3 = "WeChatMainWndForPC" in c
        if is_wx_v4 or is_wx_v3:
            # 校验进程镜像名，防止误抓其他 Qt5.15.14 第三方软件窗口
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

            # 微信 4.0 空壳代理窗口：标题固定为 "Weixin" 且不可见或尺寸极小（避免误藏英文版微信真实大主窗）
            is_shell = (t == "Weixin" and (not is_vis or w_px < 300 or h_px < 200))
            ver = 4 if is_wx_v4 else 3
            if is_shell:
                try:
                    user32.ShowWindow(hwnd, 0) # SW_HIDE 静默隐藏空壳代理窗口
                except Exception:
                    pass
                return True

            # 过滤极小的子浮窗/工具条（保留最小化或离屏主窗）
            if w_px >= 300 and h_px >= 200:
                # 优先选标题为 "微信"/"WeChat"/"Weixin" 且面积最大的可见窗口
                is_main_title = t in ("微信", "WeChat", "Weixin")
                candidates.append((is_main_title, is_vis, not is_iconic, area, hwnd, ver))
        return True
        
    cb = WNDENUMPROC(enum_proc)
    user32.EnumWindows(cb, 0)
    
    if candidates:
        candidates.sort(key=lambda x: (x[0], x[1], x[2], x[3]), reverse=True)
        return candidates[0][4], candidates[0][5]
    return None, None

def grab_wechat_window(hwnd):
    """
    开发版后台静默离屏抓图引擎（PrintWindow / DWM）：
    无论微信被其他窗口覆盖压在底层还是处于离屏隐形状态，都能静默抓取微信自身的 100% 真实画面！
    """
    try:
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        w = rect.right - rect.left
        h = rect.bottom - rect.top
        if w <= 0 or h <= 0:
            w, h = 1100, 750
            
        scale = get_window_dpi_scale(hwnd)
        
        hwnd_dc = None
        mfc_dc = None
        save_bitmap = None
        old_bitmap = None
        img = None
        try:
            hwnd_dc = user32.GetWindowDC(hwnd)
            mfc_dc = gdi32.CreateCompatibleDC(hwnd_dc)
            save_bitmap = gdi32.CreateCompatibleBitmap(hwnd_dc, w, h)
            old_bitmap = gdi32.SelectObject(mfc_dc, save_bitmap)
            
            result = user32.PrintWindow(hwnd, mfc_dc, 2)
            if not result:
                result = user32.PrintWindow(hwnd, mfc_dc, 0)
                
            if result:
                class BITMAPINFOHEADER(ctypes.Structure):
                    _fields_ = [
                        ('biSize', wintypes.DWORD),
                        ('biWidth', wintypes.LONG),
                        ('biHeight', wintypes.LONG),
                        ('biPlanes', wintypes.WORD),
                        ('biBitCount', wintypes.WORD),
                        ('biCompression', wintypes.DWORD),
                        ('biSizeImage', wintypes.DWORD),
                        ('biXPelsPerMeter', wintypes.LONG),
                        ('biYPelsPerMeter', wintypes.LONG),
                        ('biClrUsed', wintypes.DWORD),
                        ('biClrImportant', wintypes.DWORD)
                    ]
                bmi = BITMAPINFOHEADER()
                bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
                bmi.biWidth = w
                bmi.biHeight = -h # top-down
                bmi.biPlanes = 1
                bmi.biBitCount = 32
                bmi.biCompression = 0
                
                buf = ctypes.create_string_buffer(w * h * 4)
                gdi32.GetDIBits(mfc_dc, save_bitmap, 0, h, buf, ctypes.byref(bmi), 0)
                img = Image.frombuffer('RGBA', (w, h), buf, 'raw', 'BGRA', 0, 1).convert('RGB')
        finally:
            if old_bitmap and mfc_dc:
                gdi32.SelectObject(mfc_dc, old_bitmap)
            if save_bitmap:
                gdi32.DeleteObject(save_bitmap)
            if mfc_dc:
                gdi32.DeleteDC(mfc_dc)
            if hwnd_dc:
                user32.ReleaseDC(hwnd, hwnd_dc)
        
        if img and np.array(img).max() > 10:
            return img, rect, scale
        else:
            # 备用：物理截屏（按虚拟桌面多屏边界判断，支持左/上副屏；进程已 Per-Monitor DPI Aware，直接使用物理坐标不再重乘 scale）
            vx = user32.GetSystemMetrics(76)
            vy = user32.GetSystemMetrics(77)
            vw = user32.GetSystemMetrics(78) or 1920
            vh = user32.GetSystemMetrics(79) or 1080
            in_virtual_screen = (
                rect.right > vx and rect.left < (vx + vw)
                and rect.bottom > vy and rect.top < (vy + vh)
            )
            if in_virtual_screen:
                bbox = (int(rect.left), int(rect.top), int(rect.right), int(rect.bottom))
                fallback_img = ImageGrab.grab(bbox=bbox, all_screens=True).convert('RGB')
                return fallback_img, rect, scale
            return img, rect, scale
    except Exception:
        return None, None, 1.0

def activate_wechat(hwnd):
    """
    Win32 穿透提权引擎：
    突破 Windows 10/11 防抢焦点 (ASFW) 与输入队列隔离，赋予微信合法键盘输入权限。
    """
    try:
        ensure_default_desktop()
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9) # SW_RESTORE
            time.sleep(0.04)
            
        cur_fore = user32.GetForegroundWindow()
        cur_thread = user32.GetWindowThreadProcessId(cur_fore, None) if cur_fore else 0
        wx_thread = user32.GetWindowThreadProcessId(hwnd, None)
        my_thread = kernel32.GetCurrentThreadId()
        
        attached_cur = False
        attached_my = False
        try:
            if cur_thread and cur_thread != wx_thread:
                attached_cur = bool(user32.AttachThreadInput(cur_thread, wx_thread, True))
            if my_thread and my_thread != wx_thread:
                attached_my = bool(user32.AttachThreadInput(my_thread, wx_thread, True))
                
            # 瞬时穿透提升 Z-Order 并切换焦点 (SWP_NOSIZE | SWP_NOMOVE = 0x0003)
            user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0003 | 0x0040)
            user32.SetForegroundWindow(hwnd)
            user32.BringWindowToTop(hwnd)
            user32.SwitchToThisWindow(hwnd, True)
            user32.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0003)
        finally:
            if attached_cur:
                user32.AttachThreadInput(cur_thread, wx_thread, False)
            if attached_my:
                user32.AttachThreadInput(my_thread, wx_thread, False)
                
        time.sleep(0.03)
        return user32.GetForegroundWindow() == hwnd
    except Exception:
        return False

def restore_user_foreground(orig_hwnd, wx_hwnd):
    """把前台焦点还给用户原窗口：先用原来的普通方式，失败了才用线程输入附加兜底。
    不移动、不缩放任何窗口；还原失败时写一条日志，方便定位。"""
    if not orig_hwnd or orig_hwnd == wx_hwnd:
        return True
    try:
        if not user32.IsWindow(orig_hwnd):
            return False
        user32.SetForegroundWindow(orig_hwnd)          # ① 和原来完全一样的做法
        if user32.GetForegroundWindow() == orig_hwnd:
            return True
        fg = user32.GetForegroundWindow()              # ② 被 Windows 拒绝时才兜底
        fg_thread = user32.GetWindowThreadProcessId(fg, None) if fg else 0
        my_thread = kernel32.GetCurrentThreadId()
        attached = False
        try:
            if fg_thread and fg_thread != my_thread:
                attached = bool(user32.AttachThreadInput(my_thread, fg_thread, True))
            user32.SetForegroundWindow(orig_hwnd)
        finally:
            if attached:
                user32.AttachThreadInput(my_thread, fg_thread, False)
        time.sleep(0.02)
        ok = (user32.GetForegroundWindow() == orig_hwnd)
        if not ok:
            log("⚠️ [焦点还原失败] 未能把键盘焦点还给原窗口，请点一下你正在用的窗口再继续打字")
        return ok
    except Exception:
        return False

def post_click_client_point(hwnd, client_x, client_y):
    """
    通过 Win32 消息向微信窗口直接发送局部点击消息，
    绝对不调用 SetCursorPos，物理鼠标 1 个像素都不会动！
    """
    try:
        lParam = (int(client_y) << 16) | (int(client_x) & 0xFFFF)
        user32.PostMessageW(hwnd, 0x0200, 0x0000, lParam) # WM_MOUSEMOVE 先更新 Qt 内部悬停控件
        time.sleep(0.01)
        user32.PostMessageW(hwnd, 0x0201, 0x0001, lParam) # WM_LBUTTONDOWN
        time.sleep(0.02)
        user32.PostMessageW(hwnd, 0x0202, 0x0000, lParam) # WM_LBUTTONUP
        time.sleep(0.03)
    except Exception:
        pass

# =============================================================================
# 4. HIGH-PERFORMANCE ROBUST NAME MATCHING & RED BADGE FILTER
# =============================================================================
def normalize_for_match(text):
    if not text:
        return ""
    t = str(text).lower().strip()
    t = re.sub(r'\s+', '', t)
    t = t.replace('0', 'o').replace('1', 'l').replace('i', 'l')
    t_clean = re.sub(r'[\^_\~\-\.\,\'\"\`\*\#\@\!\:\;\|\/\\]', '', t)
    return t_clean

_GROUP_KEYWORDS_RE = re.compile(r'群聊|交流群|互助群|通知群|工作群|家族群|同乡群|部门群')
_GROUP_TAIL_NAME_RE = re.compile(r'^.{0,6}(?:交流群|互助群|通知群|工作群|家族群|同乡群|部门群|群聊)$')
_HEADER_TYPING_SUFFIX_RE = re.compile(r'(?:\s*[·•]\s*输入中[.…]*|\s+(?:对方)?正在输入[.…]*)$')
_FALLBACK_VOICE_DURATION_RE = re.compile(r'^\s*(\d{1,2})\s*["”\'’″′]{1,2}\s*$')

def _has_group_member_count(text):
    if not text:
        return False
    t = str(text).strip()
    if re.search(r'[\(（]\s*\d+\s*[\)）]\s*$', t):
        return True
    name_seg = re.split(r'\s+', t, maxsplit=1)[0]
    if re.search(r'[\(（]\s*\d+\s*[\)）]$', name_seg):
        return True
    parts = re.split(r'\s+', t)
    for idx in range(1, len(parts)):
        if re.match(r'^[\(（]\s*\d+\s*[\)）]$', parts[idx]):
            return True
    return False

def is_group_chat_name(text):
    if not text:
        return False
    t = str(text).strip()
    # 1. 明确包含群聊关键词
    if _GROUP_KEYWORDS_RE.search(t):
        return True
    # 2. 群人数括号标识: 如 '吃喝玩乐(25)' / '吃喝玩乐 (25) 好的' / '产品 研发 (25)'
    return _has_group_member_count(t)

def is_name_matched_strict(contact_name, whitelist, is_header=False):
    if not contact_name or not str(contact_name).strip():
        return False, ""

    def _build_fuzzy_prefix_regex(name_clean):
        tokens = []
        for ch in name_clean:
            if ch.isspace():
                continue
            low = ch.lower()
            if low in ('0', 'o'):
                tokens.append('[0oO]')
            elif low in ('1', 'i', 'l'):
                tokens.append('[1iIlL]')
            elif re.match(r'[\^_\~\-\.\,\'\"\`\*\#\@\!\:\;\|\/\\]', ch):
                tokens.append(r'[\^_\~\-\.\,\'\"\`\*\#\@\!\:\;\|\/\\]?')
            else:
                tokens.append(re.escape(ch))
        if not tokens:
            return None
        return re.compile(r'^\s*' + r'\s*'.join(tokens), re.IGNORECASE)

    c_raw = str(contact_name).strip()

    if is_header:
        # 右栏顶栏模式：顶栏仅含纯联系人/群聊标题（不含消息预览），绝不做空格后缀前缀放行
        if is_group_chat_name(c_raw):
            return False, ""
        c_title = _HEADER_TYPING_SUFFIX_RE.sub('', c_raw).strip()
        if not c_title:
            return False, ""
        has_ellipsis = bool(re.search(r'(?:\.{2,}|…+)$', c_title))
        c_stem = re.sub(r'(?:\.{2,}|…+)$', '', c_title).strip() if has_ellipsis else c_title
        norm_title = normalize_for_match(c_title)
        norm_stem = normalize_for_match(c_stem)
        if not norm_title:
            return False, ""

        for t in whitelist:
            if not isinstance(t, str):
                continue
            t_clean = t.strip()
            if not t_clean:
                continue
            norm_w = normalize_for_match(t_clean)
            if not norm_w:
                continue
            if norm_title == norm_w:
                return True, t_clean
            # 仅当顶栏实际出现省略号截断（如超长备注 "... / …"）时允许长名前缀匹配
            if has_ellipsis and len(norm_stem) >= 3 and norm_w.startswith(norm_stem) and len(norm_w) > len(norm_stem):
                return True, t_clean
        return False, ""

    # 左栏会话项模式：可能带行首红点计数 (如 "3张三")、消息预览或窄栏省略号
    raw_variants = [c_raw]
    stripped = re.sub(r'^\d{1,2}(?=[^\d])', '', c_raw).strip()
    if stripped and stripped != c_raw:
        raw_variants.append(stripped)

    for r in raw_variants:
        # 群人数括号标识始终硬拦截，无论是否命中白名单前缀
        if _has_group_member_count(r):
            return False, ""

    for r in raw_variants:
        has_ellipsis = bool(re.search(r'(?:\.{2,}|…+)$', r))
        r_stem = re.sub(r'(?:\.{2,}|…+)$', '', r).strip() if has_ellipsis else r
        norm_ocr = normalize_for_match(r)
        norm_stem = normalize_for_match(r_stem)
        if not norm_ocr:
            continue

        for t in whitelist:
            if not isinstance(t, str):
                continue
            t_clean = t.strip()
            if not t_clean or is_group_chat_name(t_clean):
                continue

            norm_w = normalize_for_match(t_clean)
            if not norm_w:
                continue
            # 1. 严格全等（允许白名单中显式配置的单字好友如 "妈"/"爸" 精确全等匹配）
            if norm_ocr == norm_w:
                return True, t_clean
            # 单字好友仅允许精确全等，不做前缀或截断容错以防串发
            if len(norm_w) < 2 or len(norm_ocr) < 2:
                continue
            # 2. 左栏前缀精准匹配（例如 "张三 好的收到" / "张三 [图片]" / "张三 明天群聊里说"）
            if norm_ocr.startswith(norm_w):
                m = re.match(re.escape(t_clean), r, re.IGNORECASE)
                if not m:
                    fuzzy_re = _build_fuzzy_prefix_regex(t_clean)
                    m = fuzzy_re.match(r) if fuzzy_re else None
                if not m:
                    continue
                tail = r[m.end():]
                if tail and re.match(r'[0-9A-Za-z\u4e00-\u9fff_\-\.]', tail[0]):
                    continue
                # 若尾部紧跟的是独立短群名（如 "张三 工作群"），拒绝防误点进群；
                # 若是私聊消息预览中自然提及（如 "张三 明天群聊里说"），正常放行不误伤
                tail_s = tail.strip()
                if tail_s and _GROUP_TAIL_NAME_RE.match(tail_s):
                    continue
                return True, t_clean
            # 3. 窄栏长名截断容错：有省略号需 >=3 字，无省略号仅允许 >=6 字长名少 1 字（杜绝 4 字短名误配 5 字白名单）
            if has_ellipsis and len(norm_stem) >= 3 and norm_w.startswith(norm_stem) and len(norm_w) > len(norm_stem):
                if not is_group_chat_name(r):
                    return True, t_clean
            if (not has_ellipsis) and len(norm_ocr) >= 6 and norm_w.startswith(norm_ocr) and len(norm_w) <= len(norm_ocr) + 1:
                if not is_group_chat_name(r):
                    return True, t_clean

    return False, ""

def has_red_badge_by_text_anchor(arr, text_box, layout, scale=1.0):
    """
    【高精度动态几何锚定红点算法（高 DPI 自适应 + 非对称纵窗防红衣误触）】：
    以 OCR 识别出的好友名字文字 Box 为基准，按窗口实时 DPI 缩放覆盖头像右上角红点与数字红圈区域；
    水平左边界卡在 sidebar_w 以内，垂直仅覆盖昵称顶边 -18*s ~ +8*s 避开头像中下部红衣误触。
    """
    total_h = layout["total_h_px"]
    sidebar_w = int(layout.get("sidebar_w", 0) or 0)
    s = max(1.0, min(3.0, float(scale or 1.0)))

    # 获取联系人文字左边缘与顶部坐标
    txt_left_x = min(pt[0] for pt in text_box)
    txt_top_y = min(pt[1] for pt in text_box)

    # 按 DPI 比例缩放头像右上角红点与数字红圈采样空间 (x: -36*s ~ -3*s，y: -18*s ~ +8*s)
    x1 = max(sidebar_w, int(round(txt_left_x - 36.0 * s)))
    x2 = max(x1, int(round(txt_left_x - 3.0 * s)))
    y1 = max(0, int(round(txt_top_y - 18.0 * s)))
    y2 = min(total_h, int(round(txt_top_y + 8.0 * s)))

    patch = arr[y1:y2, x1:x2]
    if patch.size == 0:
        return False

    # 微信原生高纯度亮红色判定（阈值随面积按 15 * s^2 同步缩放，100% 屏保持 15px）
    min_red_px = max(15, int(round(15.0 * s * s)))
    pr, pg, pb = patch[:, :, 0].astype(int), patch[:, :, 1].astype(int), patch[:, :, 2].astype(int)
    red_mask = (pr >= 200) & (pg <= 110) & (pb <= 110) & (pr > pg + 65)
    return int(np.sum(red_mask)) >= min_red_px

def extract_active_chat_title(res, layout):
    """
    顶栏好友昵称提取（Window-Size Invariant）：
    严格锁定在 X > chat_start_x 且 titlebar_h <= Y <= header_h，绝不向左越界吃进左侧搜索栏/加号或下沉到聊天气泡区。
    """
    chat_start_x = layout["chat_start_x"]
    titlebar_h = int(layout.get("titlebar_h", 0) or 0)
    header_h = layout["header_h"]
    total_w = layout["total_w_px"]
    
    title_candidates = []
    for b, txt, sc in (res or []):
        box_left = min(b[0][0], b[3][0])
        cx = (b[0][0] + b[1][0]) / 2.0
        cy = (b[0][1] + b[2][1]) / 2.0
        t_clean = txt.strip()
        
        # 严格限制在分割线右侧顶栏非按钮区域（绝不越过 chat_start_x 误识左侧 ⊕ 加号，同时放宽右界至 0.78 保留长群名 (人数)）
        if box_left >= (chat_start_x + 2) and (chat_start_x + 4) <= cx <= (chat_start_x + int(0.78 * (total_w - chat_start_x))) and titlebar_h <= cy <= header_h:
            if not t_clean or re.fullmatch(r'[+＋⊕⊗×○◯●•·\-_—=<>|/\\()\[\]{}]+', t_clean):
                continue
            if t_clean in ["最小化", "最大化", "关闭", "设置", "聊天信息", "搜索", "表情", "发送", "文件", "截图", "语音聊天", "视频聊天", "…", "...", "口", "-", "x", "X"]:
                continue
            title_candidates.append((cx, t_clean))
            
    # 按水平从左到右严格排序，确保分段识别的标题词序绝对正确
    title_candidates.sort(key=lambda x: x[0])
    return " ".join(t for _, t in title_candidates)

# =============================================================================
# 5. CHROMATIC BUBBLE PARSER & MULTI-LINE AGGREGATION
# =============================================================================
BUILTIN_IGNORED_KEYWORDS = [
    "按住鼠标", "语音输入文字", "按住说话", "按Enter发送", "按Ctrl+Enter发送", "发送(S)",
    "转换中", "正在转换", "撤回了一条消息", "以下为新消息"
]

_SYSTEM_TIME_RE = re.compile(
    r'^(?:'
    r'(?:昨天|前天|今天|星期[一二三四五六日天]|周[一二三四五六日天]|上午|下午|凌晨|中午|晚上|傍晚)\s*\d{1,2}:\d{2}'
    r'|\d{4}年\d{1,2}月\d{1,2}日(?:\s*(?:上午|下午|凌晨|中午|晚上)?\s*\d{1,2}:\d{2})?'
    r'|\d{1,2}月\d{1,2}日(?:\s*(?:上午|下午|凌晨|中午|晚上)?\s*\d{1,2}:\d{2})?'
    r'|\d{1,2}:\d{2}'
    r'|\d{1,2}/\d{2}'
    r'|\d{4}-\d{2}-\d{2}(?:\s+\d{1,2}:\d{2})?'
    r')$'
)

def extract_active_green_session_name(session_items, arr_wechat, layout, scale=None, blacklist=None):
    """
    从左侧会话列表中提取微信 4.0 绿底激活项的好友昵称（仅作为右栏顶栏空帧时的兜底）：
    1. 按文本框自身高度带统计整行绿色像素数与占比（>1200px 且占比 >=0.35），免疫上方纯绿头像误抢；
    2. 锁定绿像素峰值所在唯一激活行，剔除时间戳/日期后在首行按 X 从左到右取昵称；
    3. 若命中黑名单则直接返回 None（防止黑名单联系人的消息预览绕过过滤）；微信 3.9 灰底返回 None。
    """
    if not session_items or arr_wechat is None or not isinstance(arr_wechat, np.ndarray) or arr_wechat.ndim != 3:
        return None
    sidebar_w = int(layout["sidebar_w"])
    chat_start_x = int(layout["chat_start_x"])
    H = arr_wechat.shape[0]
    if chat_start_x <= sidebar_w or H <= 0:
        return None

    try:
        scale_val = float(scale) if scale is not None else 0.0
    except Exception:
        scale_val = 0.0
    if 0.8 <= scale_val <= 3.5:
        scale_est = scale_val
    else:
        scale_est = max(1.0, min(3.0, float(sidebar_w) / 56.0))

    pad_y = max(4, int(6 * scale_est))
    valid_green = []
    for cy, cx, text_clean, b in session_items:
        if not text_clean:
            continue
        by1 = max(0, int(min(pt[1] for pt in b)))
        by2 = min(H, int(max(pt[1] for pt in b)) + 1)
        y1 = max(0, by1 - pad_y)
        y2 = min(H, by2 + pad_y)
        patch = arr_wechat[y1:y2, sidebar_w:chat_start_x]
        if patch.size == 0:
            continue
        pr, pg, pb = patch[:, :, 0].astype(int), patch[:, :, 1].astype(int), patch[:, :, 2].astype(int)
        gmask = (pg > pr + 25) & (pg > pb + 25) & (pg > 80)
        gp = int(np.sum(gmask))
        gratio = float(np.mean(gmask))
        if gp > 1200 and gratio >= 0.35:
            valid_green.append((cy, cx, text_clean, b, gp, gratio))

    if not valid_green:
        return None

    peak = max(valid_green, key=lambda x: x[4])
    peak_y = peak[0]
    row_tol = max(48, int(42 * scale_est))
    in_bar = [x for x in valid_green if abs(x[0] - peak_y) <= row_tol]

    _date_words = ("昨天", "前天", "今天", "刚刚", "星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日")
    non_time = [
        x for x in in_bar
        if not _SYSTEM_TIME_RE.match(x[2]) and x[2] not in _date_words
    ]
    pool = non_time or in_bar
    min_cy = min(x[0] for x in pool)
    line_tol = max(12, int(10 * scale_est))
    top_line = [x for x in pool if (x[0] - min_cy) <= line_tol]
    top_line.sort(key=lambda x: x[1])
    chosen = top_line[0][2]

    if blacklist:
        if any(b_name in chosen for b_name in blacklist if isinstance(b_name, str) and b_name.strip()):
            return None
    return chosen

def parse_chat_bubbles_chromatic(res, img_rgb, layout, ignored_keywords=None, skip_voice_duration=True):
    arr = np.array(img_rgb)
    W, H = img_rgb.size
    chat_start_x = layout["chat_start_x"]
    header_h = layout["header_h"]
    input_h = layout["input_h"]
    
    # 汇总系统内置提示词 + 用户自定义屏蔽词
    all_ignored = list(BUILTIN_IGNORED_KEYWORDS)
    if ignored_keywords and isinstance(ignored_keywords, list):
        for kw in ignored_keywords:
            if kw and str(kw).strip() and str(kw).strip() not in all_ignored:
                all_ignored.append(str(kw).strip())
    
    raw_lines = []
    for b, txt, sc in (res or []):
        cx = (b[0][0] + b[1][0]) / 2.0
        cy = (b[0][1] + b[2][1]) / 2.0
        c_clean = txt.strip()
        if not c_clean:
            continue
            
        # 排除系统原生 UI 提示词与屏蔽词（如鼠标悬停输入框提示、语音“转换中...”、撤回灰条等）
        if any(bad in c_clean for bad in all_ignored):
            continue
            
        # 排除顶栏乱码与非聊天文字 (纯数字如 666, 1, 520, 21 等 100% 完整保留支持)
        if any(bad in c_clean for bad in ["P以H白", "y< o O", "查看更多", "以下为新消息", "置顶聊天"]):
            continue
        
        # 严格限定在主聊天气泡区域 (顶部避开标题栏 + 15px，底部避开输入工具栏)
        if cx > (chat_start_x + 15) and (header_h + 15) < cy < (H - int(input_h * 0.70)):
            if _SYSTEM_TIME_RE.match(c_clean):
                continue
            if c_clean in ["昨天", "前天", "星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日", "查看更多消息", "重新编辑", "发送"]:
                continue
            if any(c_clean.startswith(p) for p in ["[转账]", "微信转账", "已收款", "已被接收", "￥", "你撤回了一条消息"]):
                continue
            if "拍了拍" in c_clean:
                continue
            if skip_voice_duration:
                if mv_engine is not None and mv_engine.is_voice_duration_text(c_clean)[0]:
                    continue
                m_vd = _FALLBACK_VOICE_DURATION_RE.match(c_clean)
                if m_vd and 1 <= int(m_vd.group(1)) <= 60:
                    continue
                
            # 采样气泡底色 (外扩采样)
            min_x = max(0, int(min(pt[0] for pt in b) - 15))
            max_x = min(W, int(max(pt[0] for pt in b) + 15))
            min_y = max(0, int(min(pt[1] for pt in b) - 8))
            max_y = min(H, int(max(pt[1] for pt in b) + 8))
            
            patch = arr[min_y:max_y, min_x:max_x]
            if patch.size == 0:
                continue
            pr, pg, pb = patch[:, :, 0].astype(int), patch[:, :, 1].astype(int), patch[:, :, 2].astype(int)
            green_mask = (pg > pr + 18) & (pg > pb + 18) & (pg > 45)
            has_green_bg = np.sum(green_mask) > 15
            
            box_left = min(pt[0] for pt in b)
            box_right = max(pt[0] for pt in b)
            
            # 真彩底色判定：绿底 100% 我发，非绿底偏左侧 100% 好友发
            is_incoming = (not has_green_bg) and (box_left < (chat_start_x + int(0.55 * (W - chat_start_x))))
            raw_lines.append((cy, box_left, box_right, is_incoming, c_clean))
            
    # 按行聚类后从左到右排序，避免同一行被 OCR 拆成两框时倒序拼接
    raw_lines.sort(key=lambda x: (round(x[0] / 14.0), x[1]))
    
    # 智能多行气泡垂直合并 (< 40px)
    merged_bubbles = []
    for cy, b_left, b_right, is_inc, text in raw_lines:
        if merged_bubbles and is_inc == merged_bubbles[-1]['is_incoming'] and abs(cy - merged_bubbles[-1]['last_y']) < 40:
            merged_bubbles[-1]['text'] += "，" + text
            merged_bubbles[-1]['last_y'] = cy
        else:
            merged_bubbles.append({
                'is_incoming': is_inc,
                'first_y': cy,
                'last_y': cy,
                'text': text
            })
            
    return merged_bubbles

def extract_pending_incoming_messages(chat_bubbles):
    """
    夹层未读穿透回溯算法 (Bubble Penetration Scanner):
    寻找最后一条我方绿底气泡 (last_outgoing_idx)，
    将其下方所有的好友连发气泡全部完整聚合提取！
    """
    if not chat_bubbles:
        return [], ""
        
    last_outgoing_idx = -1
    for i in range(len(chat_bubbles) - 1, -1, -1):
        if not chat_bubbles[i]['is_incoming']:
            last_outgoing_idx = i
            break
            
    if last_outgoing_idx == -1:
        pending_bubbles = [b for b in chat_bubbles if b['is_incoming']]
    else:
        pending_bubbles = [b for b in chat_bubbles[last_outgoing_idx + 1:] if b['is_incoming']]
        
    texts = [b['text'].strip() for b in pending_bubbles if b['text'].strip()]
    combined_text = "，".join(texts)
    return pending_bubbles, combined_text

# =============================================================================
# 6. LLM BRAIN & INSTANT PURE TEXT GENERATION (0 ARTIFICIAL LATENCY)
# =============================================================================
def clean_ai_reply(reply):
    if not reply:
        return ""
    # 1. 剥离闭合及截断未闭合的 <think> 推理链，防止思维草稿泄露给好友
    reply = re.sub(r'<think>.*?</think>', '', reply, flags=re.DOTALL | re.IGNORECASE)
    reply = re.sub(r'<think>.*$', '', reply, flags=re.DOTALL | re.IGNORECASE)
    # 2. 仅清理成对 Markdown 语法与标题前缀，不误伤正文中的 user_name / 2*3=6 / URL
    reply = re.sub(r'(?m)^\s{0,3}#{1,6}\s+', '', reply)
    reply = re.sub(r'\*\*(.+?)\*\*', r'\1', reply, flags=re.DOTALL)
    reply = re.sub(r'__(.+?)__', r'\1', reply, flags=re.DOTALL)
    reply = re.sub(r'`([^`]+)`', r'\1', reply)
    reply = reply.strip()
    # 3. 仅当整条回复被成对引号包裹时剥离（保留正文内正常括号说明如 "明天见（大概8点）"）
    if (reply.startswith('"') and reply.endswith('"')) or (reply.startswith('“') and reply.endswith('”')):
        if len(reply) >= 2:
            reply = reply[1:-1].strip()
    return reply

def resolve_friend_persona(cfg, sender):
    """按好友备注名解析千人千面专属人设，支持去空格/忽略大小写容错及「默认」兜底。"""
    fp = cfg.get("friend_personas")
    if not isinstance(fp, dict) or not fp:
        return "", None, False

    target = str(sender or "").strip()
    if target:
        # 1. 精确匹配
        val = fp.get(target)
        if isinstance(val, str) and val.strip():
            return val.strip(), target, False
        # 2. 去首尾空格匹配
        for k, v in fp.items():
            if isinstance(k, str) and isinstance(v, str) and k.strip() == target and v.strip():
                return v.strip(), k.strip(), False
        # 3. 忽略大小写匹配（兼容英文备注/昵称大小写差异）
        target_low = target.lower()
        for k, v in fp.items():
            if isinstance(k, str) and isinstance(v, str) and k.strip().lower() == target_low and v.strip():
                return v.strip(), k.strip(), False

    # 4. 兜底匹配「默认」键
    for k, v in fp.items():
        if isinstance(k, str) and isinstance(v, str) and k.strip() == "默认" and v.strip():
            return v.strip(), "默认", True

    return "", None, False

def generate_ai_reply(sender, message_content, images=None):
    global _LAST_GEN_ERROR_KIND, _LAST_NO_KEY_LOG_TS
    _LAST_GEN_ERROR_KIND = None
    cfg = load_config()
    now_time = time.strftime("%H:%M")

    custom_prompt = (cfg.get("system_prompt") or "").strip()
    persona_desc, matched_key, is_default_fallback = resolve_friend_persona(cfg, sender)

    output_rule = (
        "【微信输出底线】：只输出最终发给对方的一段自然微信口语；"
        "禁止括号心理或动作描写，禁止 Markdown 符号与分点列表，禁止透露 AI 或机器人身份。"
    )

    if persona_desc and not is_default_fallback:
        log(f"🎭 [千人千面] 已为【{sender}】命中专属人设（键：{matched_key}）")
    elif persona_desc and is_default_fallback:
        log(f"🎭 [千人千面] 好友【{sender}】未单独配置，已回落【默认】人设")

    if custom_prompt:
        if persona_desc and not is_default_fallback:
            system_prompt = (
                f"{custom_prompt}\n"
                f"【当前互动好友】：好友【{sender}】，当前时间{now_time}。\n"
                f"【该好友专属人设（最高优先级）】：{persona_desc}\n"
                f"【优先级规则】：若上述【该好友专属人设】的称呼、关系定位或语气风格与前文全局人设存在冲突，"
                f"必须严格以【该好友专属人设】为准覆盖执行，仅继承通用的去AI味与防暴露底线。\n"
                f"{output_rule}"
            )
        elif persona_desc and is_default_fallback:
            system_prompt = (
                f"{custom_prompt}\n"
                f"【当前互动好友】：好友【{sender}】，当前时间{now_time}。\n"
                f"【默认好友人设补充】：{persona_desc}\n"
                f"{output_rule}"
            )
        else:
            system_prompt = (
                f"{custom_prompt}\n"
                f"【当前互动好友】：好友【{sender}】，当前时间{now_time}。\n"
                f"{output_rule}"
            )
    else:
        fallback_persona = persona_desc or "自然随和、有来有回的真人微信好友"
        system_prompt = (
            f"你就是微信账号的主人本人（真实真人），正在用手机与好友【{sender}】微信聊天，当前时间{now_time}。\n"
            f"【专属人设风格】：{fallback_persona}\n"
            f"{output_rule}"
        )
    
    # 个人知识库检索增强（热加载、全程异常兜底，不影响原有稳定回复链路）
    if kb_engine is not None:
        kb_cfg = cfg.get("knowledge_base")
        if not isinstance(kb_cfg, dict):
            kb_cfg = {"enabled": True}
        if kb_cfg.get("enabled", True):
            try:
                kb_res = kb_engine.retrieve_for_query(message_content, kb_cfg)
                kb_block = kb_engine.build_kb_prompt_block(kb_res)
                if kb_block:
                    system_prompt += kb_block
                    mode = kb_res.get("mode", "")
                    ms = kb_res.get("elapsed_ms", 0)
                    if mode == "direct":
                        log(f"📚 [知识库直通] 全量挂载 {kb_res.get('total_enabled_docs', 0)} 份文档 ({kb_res.get('total_enabled_chars', 0)} 字, {ms}ms)")
                    else:
                        hit_names = list(dict.fromkeys(h.get("doc_name", "") for h in kb_res.get("hits", [])))
                        log(f"📚 [知识库命中] BM25 召回 {len(kb_res.get('hits', []))} 段 ({', '.join(hit_names[:3])}, {ms}ms)")
            except Exception as e:
                log(f"⚠️ [知识库检索异常，已降级为常规回复] {e}")

    oa = cfg.get("openai_api") or {}
    # 优先读取 GUI 维护的 openai_api.*，仅当为空时兼容遗留顶层键
    api_base = str(oa.get("api_base") or cfg.get("api_url") or "https://api.xiaomimimo.com/v1").strip().rstrip("/")
    url = api_base if api_base.endswith("/chat/completions") else f"{api_base}/chat/completions"
    key = oa.get("api_key") or cfg.get("api_key") or ""
    model = oa.get("model") or cfg.get("api_model") or "mimo-v2.6-flash"
    temperature = cfg_float(oa, "temperature", 0.7)
    
    if not key or not url:
        _LAST_GEN_ERROR_KIND = "no_key"
        now_k = time.time()
        if (now_k - _LAST_NO_KEY_LOG_TS) >= 30.0:
            _LAST_NO_KEY_LOG_TS = now_k
            log("⚠️ [未配置 API Key] 未检测到 API Key，暂缓自动回复。请先在控制中心【AI 引擎设置】中配置有效 Key（保存后将自动恢复）！")
        return ""
        
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    history = API_CONVERSATION_HISTORY.get(sender, [])
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(history[-8:])

    has_images = bool(images and mv_engine is not None)
    if has_images:
        user_content = mv_engine.build_multimodal_user_content(message_content, images)
        history_user_summary = f"[发来{len(images)}张图片] {message_content}".strip() if message_content else f"[发来{len(images)}张图片]"
    else:
        user_content = message_content
        history_user_summary = message_content

    messages.append({"role": "user", "content": user_content})
    
    payload = {"model": model, "messages": messages, "temperature": temperature}
    req_timeout = 25 if has_images else 12
    try:
        img_tag = f" (含 {len(images)} 张图片)" if has_images else ""
        log(f"🤖 正在调用大模型 ({model}) 回复【{sender}】{img_tag}...")
        res = requests.post(url, headers=headers, json=payload, timeout=req_timeout)
        if res.status_code == 200:
            reply = res.json()["choices"][0]["message"]["content"]
            cleaned = clean_ai_reply(reply)
            return cleaned
        elif has_images and res.status_code in (400, 422):
            log(f"⚠️ [多模态视觉受阻 HTTP {res.status_code}] 当前模型 ({model}) 可能不支持图片输入：{res.text[:120]}")
            if (message_content or "").strip():
                log("↩️ [自动降级] 已自动退回纯文本模式重试回复...")
                messages[-1] = {"role": "user", "content": message_content}
                res2 = requests.post(url, headers=headers, json={"model": model, "messages": messages, "temperature": temperature}, timeout=12)
                if res2.status_code == 200:
                    cleaned = clean_ai_reply(res2.json()["choices"][0]["message"]["content"])
                    return cleaned
                else:
                    log(f"⚠️ [降级纯文本请求失败 HTTP {res2.status_code}] {res2.text[:100]}")
        else:
            log(f"⚠️ [API HTTP {res.status_code}] {res.text[:100]}")
    except Exception as e:
        log(f"⚠️ [API 请求异常] {e}")

    _LAST_GEN_ERROR_KIND = "api_error"
    return ""

def record_conversation_turn(sender, message_content, images, assistant_reply):
    """仅在消息实际发送成功且回复非空后记录多轮历史，避免发送失败重试污染上下文"""
    cleaned = (assistant_reply or "").strip()
    if not sender or not cleaned:
        return
    if images:
        user_summary = f"[发来{len(images)}张图片] {message_content}".strip() if message_content else f"[发来{len(images)}张图片]"
    else:
        user_summary = (message_content or "").strip() or "[空消息]"
    history = list(API_CONVERSATION_HISTORY.get(sender, []))
    history.append({"role": "user", "content": user_summary})
    history.append({"role": "assistant", "content": cleaned})
    _lru_set(API_CONVERSATION_HISTORY, sender, history[-10:])

def count_green_bubble_metrics(img, layout):
    """
    计算聊天视窗底部两个关键特征带的绿底像素分布：
    1. tot_green: 底部 220px 偏右侧整体绿底像素总数
    2. bot_green: 最贴近输入框的最后 80px 窄带右侧绿底像素数（最新发出气泡必定落入此区域）
    """
    if not img:
        return 0, 0
    try:
        W, H = img.size
        arr_v = np.array(img)
        chat_start_x = layout["chat_start_x"]
        input_h = layout["input_h"]
        
        # 区域 1: 底部 220px 整体监控区 (从 0.35 偏移起，严格锚定右侧我方气泡轨，杜绝对方发绿色表情包的干扰)
        y1_tot = max(0, int(H - input_h - 220))
        y2_tot = min(H, int(H - input_h + 10))
        x1_tot = int(chat_start_x + 0.35 * (W - chat_start_x))
        x2_tot = min(W, int(W - 10))
        
        patch_tot = arr_v[y1_tot:y2_tot, x1_tot:x2_tot]
        tot_green = 0
        if patch_tot.size > 0:
            pr = patch_tot[:, :, 0].astype(int)
            pg = patch_tot[:, :, 1].astype(int)
            pb = patch_tot[:, :, 2].astype(int)
            mask_tot = (pg > pr + 18) & (pg > pb + 18) & (pg > 45)
            tot_green = int(np.sum(mask_tot))
            
        # 区域 2: 贴底 80px 最新气泡锚定区 (只监控最下方刚长出的新气泡)
        y1_bot = max(0, int(H - input_h - 80))
        y2_bot = min(H, int(H - input_h))
        x1_bot = int(chat_start_x + 0.35 * (W - chat_start_x))
        x2_bot = min(W, int(W - 20))
        
        patch_bot = arr_v[y1_bot:y2_bot, x1_bot:x2_bot]
        bot_green = 0
        if patch_bot.size > 0:
            pr_b = patch_bot[:, :, 0].astype(int)
            pg_b = patch_bot[:, :, 1].astype(int)
            pb_b = patch_bot[:, :, 2].astype(int)
            mask_bot = (pg_b > pr_b + 18) & (pg_b > pb_b + 18) & (pg_b > 45)
            bot_green = int(np.sum(mask_bot))
            
        return tot_green, bot_green
    except Exception:
        return 0, 0

def verify_diff_bubble_success(img_pre, img_post, layout):
    """
    【严谨差分动态绿底增量闭环验收引擎（三态架构）】：
    返回值三态：
      True: 明确成功（差分检测到新长出的绿底气泡增量）
      False: 明确失败（画面清晰但确实未检测到新绿底增量，允许进入受控重试）
      "UNCERTAIN": 无法判定（截图异常、画面全黑或 DWM 离屏抓取受阻，安全熔断终止重试以防重复发送）
    """
    if not img_pre or not img_post:
        return "UNCERTAIN"
    try:
        arr_pre = np.array(img_pre)
        arr_post = np.array(img_post)
        if arr_pre.max() <= 10 or arr_post.max() <= 10:
            return "UNCERTAIN"
    except Exception:
        return "UNCERTAIN"

    pre_tot, pre_bot = count_green_bubble_metrics(img_pre, layout)
    post_tot, post_bot = count_green_bubble_metrics(img_post, layout)
    
    # 判定规则：满足底部高速增量特征即证明新气泡生成
    has_bottom_anchor_spawn = (post_bot >= 40 and (post_bot - pre_bot) >= 30)
    has_total_green_growth = ((post_tot - pre_tot) >= 50)
    
    if has_bottom_anchor_spawn or has_total_green_growth:
        return True

    # 兼容新会话/短会话（消息位于聊天区上方，底部 220px 仍为空白）与底部长绿气泡被顶出的场景：
    # 对比全聊天区右侧“发送前非绿、发送后变为微信绿底”的新增聚集像素块，绝不受旧气泡干扰
    try:
        if arr_pre.shape == arr_post.shape and arr_pre.ndim == 3:
            H, W = arr_post.shape[:2]
            chat_start_x = int(layout.get("chat_start_x", 320))
            header_h = int(layout.get("header_h", 70))
            input_h = int(layout.get("input_h", 140))
            y1 = max(0, header_h + 8)
            y2 = min(H, max(y1 + 1, H - input_h + 5))
            x1 = min(W - 1, max(0, int(chat_start_x + 0.35 * (W - chat_start_x))))
            x2 = min(W, max(x1 + 1, W - 10))
            p_pre = arr_pre[y1:y2, x1:x2]
            p_post = arr_post[y1:y2, x1:x2]
            if p_pre.size > 0 and p_post.size > 0:
                g_pre = (
                    (p_pre[:, :, 1].astype(int) > p_pre[:, :, 0].astype(int) + 18)
                    & (p_pre[:, :, 1].astype(int) > p_pre[:, :, 2].astype(int) + 18)
                    & (p_pre[:, :, 1].astype(int) > 45)
                )
                g_post = (
                    (p_post[:, :, 1].astype(int) > p_post[:, :, 0].astype(int) + 18)
                    & (p_post[:, :, 1].astype(int) > p_post[:, :, 2].astype(int) + 18)
                    & (p_post[:, :, 1].astype(int) > 45)
                )
                spawn_mask = g_post & (~g_pre)
                # 要求至少连续 5 行出现较宽的新绿底像素带且总量 >= 60，杜绝抗锯齿/噪点误判
                row_counts = np.sum(spawn_mask, axis=1)
                if int(np.sum(spawn_mask)) >= 60 and int(np.sum(row_counts >= 8)) >= 5:
                    return True
    except Exception:
        pass
    return False

def safe_clipboard_copy(text, retries=3, delay=0.03):
    """
    带冲突退避重试的剪贴板安全写入函数：
    有效化解 Windows 剪贴板历史 (Win+V)、杀软或浏览器占用导致的 OpenClipboard 冲突。
    """
    for i in range(retries):
        try:
            pyperclip.copy(text)
            return True
        except Exception:
            if i < retries - 1:
                time.sleep(delay)
    return False

def send_reply_instant(hwnd, rect, layout, target, final_reply):
    """
    极速秒回直达引擎（局部消息投递，0 弹窗 0 鼠标物理移动）：
    1. 预检当前顶栏目标并智能纠偏
    2. 剪贴板安全原子写入
    3. Win32 穿透提权与击键前前台强校验 (必须 GetForegroundWindow() == hwnd，绝不盲发按键防串窗)
    4. 动态自适应几何坐标模拟点击输入框聚焦 (0 鼠标物理移动)
    5. Ctrl+V 与 Enter 极速注入
    6. 平稳切回用户原窗口 (彻底废除 HWND_BOTTOM 压底)
    7. 动态差分绿底增量严谨闭环验收
    """
    # --- 发送前核验 (Pre-Flight Verification) ---
    img_now, cur_rect, cur_scale = grab_wechat_window(hwnd)
    if not img_now:
        log(f"⚠️ [发送前核验失败] 无法获取微信画面，终止发送防误触")
        return False
        
    cur_W, cur_H = img_now.size
    cur_layout = compute_wechat_layout(cur_W, cur_H, img_now, scale=cur_scale)
    cur_rois = get_wechat_roi_boxes(cur_layout)
    
    # 阶段 1（95%+ 极速路径）：仅裁切顶栏标题区 100% 原始分辨率 OCR（免整窗扫描，兼容 200% DPI）
    res_hdr_now = ocr_crop_roi(img_now, cur_rois["header"], max_w=1400)
    cur_title = extract_active_chat_title(res_hdr_now, cur_layout)
    is_right_target = is_name_matched_strict(cur_title, [target], is_header=True)[0] if cur_title else False
    
    # 阶段 2（仅当顶栏不是目标好友时，按需补跑左侧会话列表 ROI 重定向纠偏）
    if not is_right_target:
        log(f"⚠️ [发送前纠偏] 检测到窗口偏离（当前为【{cur_title or '非目标'}】），正在重定向锁定【{target}】...")
        res_sb_now = ocr_crop_roi(img_now, cur_rois["sidebar"], max_w=800)
        found_cand_y = None
        sidebar_w = cur_layout["sidebar_w"]
        chat_start_x = cur_layout["chat_start_x"]
        for b, txt, sc in res_sb_now:
            cx = (b[0][0] + b[1][0]) / 2.0
            cy = (b[0][1] + b[2][1]) / 2.0
            if sidebar_w <= cx <= chat_start_x and (cur_layout["header_h"] + 5) <= cy <= (cur_H - 20):
                if is_name_matched_strict(txt.strip(), [target])[0]:
                    found_cand_y = cy
                    break
                    
        if found_cand_y is not None:
            click_x = int(sidebar_w + 0.45 * (chat_start_x - sidebar_w))
            post_click_client_point(hwnd, click_x, int(found_cand_y))
            time.sleep(0.30)  # 等待 Qt5 完成右侧视窗切换渲染
            # 🔥 纠偏后二次核验：重新抓图仅裁切顶栏 ROI 复核，绝不盲信点击一定生效（防串发红线）
            img_chk, _, chk_scale = grab_wechat_window(hwnd)
            if not img_chk:
                log(f"🚫 [安全熔断] 纠偏后无法抓图复核顶栏，放弃本次发送防串发！")
                return False
            chk_W, chk_H = img_chk.size
            chk_layout = compute_wechat_layout(chk_W, chk_H, img_chk, scale=chk_scale)
            chk_rois = get_wechat_roi_boxes(chk_layout)
            res_hdr = ocr_crop_roi(img_chk, chk_rois["header"], max_w=1400)
            chk_title = extract_active_chat_title(res_hdr, chk_layout)
            if not (chk_title and is_name_matched_strict(chk_title, [target], is_header=True)[0]):
                log(f"🚫 [安全熔断] 纠偏后顶栏仍为【{chk_title or '非目标'}】，点击未生效，放弃本次发送防串发！")
                return False
            cur_W, cur_H, cur_layout = chk_W, chk_H, chk_layout
            log(f"🎯 [后台静默纠偏] 已重新切入【{target}】聊天视窗（顶栏复核通过）")
        else:
            log(f"🚫 [安全熔断] 未在列表中定位到目标【{target}】，放弃本次发送以防串发！")
            return False
            
    log(f"📤 正在回复【{target}】: {final_reply}")
    
    # 剪贴板原子快照保护
    user_old_clip = None
    try:
        user_old_clip = pyperclip.paste()
    except Exception:
        pass
        
    user_orig_hwnd = user32.GetForegroundWindow()
    send_success = False
    send_unverified = False
    
    for attempt in range(1, 3):
        # 1. 剪贴板安全写入
        if not safe_clipboard_copy(final_reply, retries=3, delay=0.03):
            log(f"⚠️ [剪贴板写入受阻(尝试 {attempt}/2)] 系统剪贴板被占用，稍后重试...")
            time.sleep(0.05)
            continue
        time.sleep(0.02)
        
        # 2. 发送前基线图像抓取 (用于差分验收)
        img_pre, _, _ = grab_wechat_window(hwnd)
        
        # 3. Win32 穿透提权激活微信
        activate_wechat(hwnd)
        time.sleep(0.03)
        
        # 🔥 关键安全红线：击键前强校验前台窗口！
        cur_fore = user32.GetForegroundWindow()
        if cur_fore != hwnd:
            log(f"🚫 [安全熔断(尝试 {attempt}/2)] 微信窗口未夺取到前台焦点 (当前前台HWND={cur_fore})，坚决终止按键模拟防串窗！")
            time.sleep(0.15)
            continue
            
        # 4. 动态自适应几何坐标模拟点击输入框聚焦 (0 鼠标物理移动)
        # 根据校准后的 chat_start_x 与 input_h 计算安全中心，避开底部图标栏与顶部视窗分割线
        input_safe_y = int(cur_H - cur_layout["input_h"] * 0.55)
        input_safe_x = int(cur_layout["chat_start_x"] + 0.40 * (cur_W - cur_layout["chat_start_x"]))
        post_click_client_point(hwnd, input_safe_x, input_safe_y)
        time.sleep(0.03)
        
        # 二次复验前台归属
        if user32.GetForegroundWindow() != hwnd:
            log(f"🚫 [安全熔断(尝试 {attempt}/2)] 点击输入框时光标脱失，终止击键！")
            continue
            
        # 5. 极速键盘事件注入 (Ctrl+V 与 Enter)
        try:
            # Ctrl+V 粘贴
            user32.keybd_event(0x11, 0, 0, 0)
            user32.keybd_event(0x56, 0, 0, 0)
            time.sleep(0.02)
            user32.keybd_event(0x56, 0, 0x0002, 0)
            user32.keybd_event(0x11, 0, 0x0002, 0)
            time.sleep(0.04)
            
            # 回车发送
            user32.keybd_event(0x0D, 0, 0, 0)
            time.sleep(0.02)
            user32.keybd_event(0x0D, 0, 0x0002, 0)
            time.sleep(0.04)
        finally:
            # 6. 平稳恢复用户原本的前台窗口 (坚决废除 HWND_BOTTOM 压底！)
            restore_user_foreground(user_orig_hwnd, hwnd)
                
        # 7. 渲染沉降与严谨差分动态绿底增量闭环验收
        time.sleep(0.35) # 等待微信 Qt5 气泡动画与排版彻底沉降
        img_post, _, _ = grab_wechat_window(hwnd)
        verdict = verify_diff_bubble_success(img_pre, img_post, cur_layout)
        if verdict is True:
            send_success = True
            break
        elif verdict == "UNCERTAIN":
            log(f"⚠️ [闭环验收异常] 离屏画面抓取受阻无法比对，安全熔断终止重试以防向好友【{target}】重复发消息！")
            send_success = True
            send_unverified = True
            break
        else:
            log(f"⚠️ [发送闭环验收未通过(尝试 {attempt}/2)] 未检测到新长出的绿底气泡增量，执行强力二次重试...")
            time.sleep(0.12)
            
    # 还原用户原本的剪贴板 (仅当原剪贴板为非空文本时写回，避免冲掉用户复制的图片/文件)
    if user_old_clip:
        safe_clipboard_copy(user_old_clip, retries=2, delay=0.02)
        
    if send_success and send_unverified:
        log(f"⚠️ [发送未验证] 已按发出处理并登记防重复，但未能抓图验证好友【{target}】是否收到，请留意确认！")
    elif send_success:
        log(f"✅ [后台静默秒回成功] 已回复【{target}】！(物理鼠标 0 移动，瞬态焦点已复原)")
    else:
        log(f"❌ [发送脱靶告警] 2 次重试后均未检测到绿底气泡增量！")
        
    return send_success

# =============================================================================
# 7. 左右双轨协同感知引擎 (DUAL-TRACK COLLABORATIVE ENGINE)
# =============================================================================
def scan_and_reply_wechat(hwnd):
    global LAST_CHAT_HASH, LAST_SIDEBAR_HASH, LAST_HEADER_HASH, LAST_FULL_SCAN_TIME
    global LAST_LAYOUT_KEY, LAST_HEADER_OCR, LAST_SIDEBAR_OCR, LAST_CHAT_OCR
    global _WECHAT_ICONIC_PAUSED
    ensure_default_desktop()
    # 微信被最小化时客户区不渲染 (GetWindowRect 只剩 157x25 占位)，此时无图可抓，直接跳过本轮，
    # 严禁擅自后台强行 SW_RESTORE 打断用户操作。
    try:
        if user32.IsIconic(hwnd):
            if not _WECHAT_ICONIC_PAUSED:
                _WECHAT_ICONIC_PAUSED = True
                log("⏸️ [暂停监听] 检测到微信已被最小化，AI 暂缓抓图回复（还原微信或点「隐藏微信至离屏」即可恢复）。")
            return
        if _WECHAT_ICONIC_PAUSED:
            _WECHAT_ICONIC_PAUSED = False
            log("▶️ [恢复监听] 微信窗口已还原/离屏，AI 自动回复已恢复运行。")
    except Exception:
        pass
    cfg = load_config()
    
    img_wechat, rect, scale = grab_wechat_window(hwnd)
    if not img_wechat:
        return
        
    W, H = img_wechat.size
    if W <= 100 or H <= 100:
        return
        
    arr_wechat = np.array(img_wechat)
    layout = compute_wechat_layout(W, H, arr_wechat, scale=scale)
    rois = get_wechat_roi_boxes(layout)
    
    # -------------------------------------------------------------------------
    # ⚡ 三轨像素级动态感知哨兵 (Pixel Sentinel + 分轨 ROI 哈希缓存，零无效 OCR 空转)
    # -------------------------------------------------------------------------
    crop_x1 = max(0, int(layout["chat_start_x"] + 10))
    crop_y1 = max(0, int(layout["header_h"] + 10))
    crop_x2 = min(W, int(W - 5))
    crop_y2 = min(H, int(H - int(layout["input_h"] * 0.70)))
    
    chat_patch = arr_wechat[crop_y1:crop_y2, crop_x1:crop_x2]
    curr_chat_hash = hashlib.md5(chat_patch.tobytes()).hexdigest()
    
    hdr_x1, hdr_y1, hdr_x2, hdr_y2 = rois["header"]
    header_patch = arr_wechat[hdr_y1:hdr_y2, hdr_x1:hdr_x2]
    curr_header_hash = hashlib.md5(header_patch.tobytes()).hexdigest()
    
    sidebar_patch = arr_wechat[:, :layout["chat_start_x"]]
    sr, sg, sb = sidebar_patch[:, :, 0].astype(int), sidebar_patch[:, :, 1].astype(int), sidebar_patch[:, :, 2].astype(int)
    red_mask = (sr >= 190) & (sg <= 115) & (sb <= 115) & (sr > sg + 55)
    has_red_pixels = np.sum(red_mask) >= 15
    
    curr_sidebar_hash = hashlib.md5(sidebar_patch.tobytes()).hexdigest()
    now_ts = time.time()

    # 定期淘汰超过 90 秒的过期重试记录，避免重试字典残留导致像素哨兵快路径永久失效
    if SEND_FAIL_RETRY:
        expired_retries = [
            k for k, v in SEND_FAIL_RETRY.items()
            if (now_ts - (v[1] if isinstance(v, tuple) else 0.0)) > 90.0
        ]
        for ek in expired_retries:
            SEND_FAIL_RETRY.pop(ek, None)
    if GEN_FAIL_RETRY:
        expired_gen = [
            k for k, v in GEN_FAIL_RETRY.items()
            if (now_ts - (v[2] if isinstance(v, tuple) and len(v) >= 3 else 0.0)) > 180.0
        ]
        for ek in expired_gen:
            GEN_FAIL_RETRY.pop(ek, None)
    has_due_gen_retry = any(
        (now_ts >= v[1]) for v in GEN_FAIL_RETRY.values() if isinstance(v, tuple) and len(v) >= 2
    )
    
    layout_key = (
        W, H,
        layout["sidebar_w"], layout["chat_start_x"],
        layout.get("titlebar_h", 0), layout["header_h"], layout["input_h"],
    )
    layout_changed = (layout_key != LAST_LAYOUT_KEY)
    header_changed = layout_changed or (curr_header_hash != LAST_HEADER_HASH) or (LAST_HEADER_OCR is None)
    sidebar_changed = layout_changed or (curr_sidebar_hash != LAST_SIDEBAR_HASH) or (LAST_SIDEBAR_OCR is None)
    chat_changed = layout_changed or (curr_chat_hash != LAST_CHAT_HASH) or (LAST_CHAT_OCR is None)
    
    # 若三轨画面均无像素变动、无红点、无待重试任务且距离上次扫描 < 1.0 秒：直接 20ms 极速放行！
    if (not header_changed) and (not sidebar_changed) and (not chat_changed) and not has_red_pixels and not SEND_FAIL_RETRY and not has_due_gen_retry and (now_ts - LAST_FULL_SCAN_TIME) < 1.0:
        return
        
    LAST_LAYOUT_KEY = layout_key
    LAST_HEADER_HASH = curr_header_hash
    LAST_SIDEBAR_HASH = curr_sidebar_hash
    LAST_CHAT_HASH = curr_chat_hash
    LAST_FULL_SCAN_TIME = now_ts
    
    # 按需分轨局部 ROI 精准裁剪 OCR（未变动区域 0ms 直接复用缓存，非白名单静态红点不再空转整窗 OCR）
    if header_changed:
        LAST_HEADER_OCR = ocr_crop_roi(img_wechat, rois["header"], max_w=1400)
    if sidebar_changed:
        LAST_SIDEBAR_OCR = ocr_crop_roi(img_wechat, rois["sidebar"], max_w=800)
    if chat_changed:
        LAST_CHAT_OCR = ocr_crop_roi(img_wechat, rois["chat"], max_w=1280)
        
    res_header = LAST_HEADER_OCR or []
    res_sidebar = LAST_SIDEBAR_OCR or []
    res_chat = LAST_CHAT_OCR or []
    if not (res_header or res_sidebar or res_chat):
        return
        
    whitelist_mode = cfg.get("whitelist_mode", True)
    whitelist = [w for w in (cfg.get("whitelist") or []) if isinstance(w, str)]
    blacklist = [b for b in (cfg.get("blacklist") or []) if isinstance(b, str)]
    ignored_keywords = cfg.get("ignored_keywords", [])

    def is_valid_non_whitelist_target(name_str):
        if not name_str or len(str(name_str).strip()) < 2:
            return False
        n = str(name_str).strip()
        if any(b_name in n for b_name in blacklist if b_name.strip()):
            return False
        # 群聊防火墙：精准检测群人数标识 (如 "(25)"、" (25)") 与群关键词，排除消息预览中的量词数字 (如 "(2)楼"、"(5)分")
        if is_group_chat_name(n):
            return False
        if n in ["微信", "搜索", "文件传输助手", "朋友圈", "订阅号", "服务通知", "腾讯新闻"]:
            return False
        return True
    
    sidebar_w = layout["sidebar_w"]
    chat_start_x = layout["chat_start_x"]
    
    # -------------------------------------------------------------------------
    # 轨 1: 左侧会话全局看板 (提取高浓度绿色激活项 & 红点列表)
    # -------------------------------------------------------------------------
    session_items = []
    for b, txt, sc in res_sidebar:
        cx = (b[0][0] + b[1][0]) / 2.0
        cy = (b[0][1] + b[2][1]) / 2.0
        if sidebar_w <= cx <= chat_start_x and (layout["header_h"] + 5) <= cy <= (layout["total_h_px"] - 20):
            session_items.append((cy, cx, txt.strip(), b))
            
    session_items.sort(key=lambda x: x[0])
    
    active_green_text = extract_active_green_session_name(
        session_items, arr_wechat, layout, scale=scale, blacklist=blacklist
    )
    red_badge_candidates = []
    
    for cy, cx, text_clean, b in session_items:
        if any(b_name in text_clean for b_name in blacklist if b_name.strip()):
            continue
            
        # 判定是否有新消息红点 (基于文字动态几何锚定)
        if whitelist_mode:
            matched, target = is_name_matched_strict(text_clean, whitelist)
        else:
            matched = is_valid_non_whitelist_target(text_clean)
            # 提取纯净的好友昵称（剥离行首红点计数与尾部消息预览）
            clean_name = re.sub(r'^\d{1,2}(?=[^\d])', '', text_clean).strip()
            target = re.split(r'\s+', clean_name, maxsplit=1)[0].strip()
        if matched and has_red_badge_by_text_anchor(arr_wechat, b, layout, scale=scale):
            red_badge_candidates.append((cy, target))
                
    # -------------------------------------------------------------------------
    # 轨 2: 右侧微观聊天区 (提取顶栏标题 & 消息气泡)
    # -------------------------------------------------------------------------
    active_right_title = extract_active_chat_title(res_header, layout)
    
    # -------------------------------------------------------------------------
    # 🌟 会话目标识别与门禁 (Whitelist Gating / Non-Whitelist Firewall)
    # -------------------------------------------------------------------------
    current_active_target = None

    # 群聊/黑名单右栏硬熔断：PC 微信仅右栏顶栏带 "(人数)" 标识，右栏一旦判定为群聊或黑名单，
    # 严禁再回落查左栏 active_green_text（防止被无 "(人数)" 的左栏击穿防火墙）
    right_hard_blocked = False
    if active_right_title:
        if is_group_chat_name(active_right_title):
            right_hard_blocked = True
        elif not whitelist_mode and not is_valid_non_whitelist_target(active_right_title):
            right_hard_blocked = True
        elif blacklist and is_name_matched_strict(active_right_title, blacklist)[0]:
            right_hard_blocked = True

    if not right_hard_blocked:
        if whitelist_mode:
            # 白名单模式：右栏顶栏采用严格全等匹配防复合名/短名串发，仅右栏无标题时才回落左栏绿条
            if active_right_title:
                matched_right, right_target = is_name_matched_strict(active_right_title, whitelist, is_header=True)
                if matched_right:
                    current_active_target = right_target
                    
            if not current_active_target and not active_right_title and active_green_text:
                matched_left, left_target = is_name_matched_strict(active_green_text, whitelist, is_header=False)
                if matched_left:
                    current_active_target = left_target
        else:
            # 非白名单模式：允许回复普通单人好友，强制过滤黑名单、服务号与群聊
            if active_right_title and is_valid_non_whitelist_target(active_right_title):
                current_active_target = active_right_title.strip()
            elif active_green_text and is_valid_non_whitelist_target(active_green_text):
                clean_green = re.sub(r'^\d{1,2}(?=[^\d])', '', active_green_text).strip()
                current_active_target = re.split(r'\s+', clean_green, maxsplit=1)[0].strip()
    
    if current_active_target:
        enable_image_vision = bool(cfg.get("enable_image_vision", True))
        enable_voice_to_text = bool(cfg.get("enable_voice_to_text", False))

        chat_bubbles = parse_chat_bubbles_chromatic(
            res_chat, img_wechat, layout, ignored_keywords,
            skip_voice_duration=True
        )

        # 🎙️ 步骤 A: 语音自动转文字（仅当开启且存在未转写的左侧语音气泡时安全触发）
        if mv_engine is not None and enable_voice_to_text:
            try:
                now_v = time.time()
                # 清理 5 分钟前的语音去重缓存
                expired_keys = [k for k, ts in VOICE_CONVERTED_CACHE.items() if now_v - ts > 300]
                for ek in expired_keys:
                    VOICE_CONVERTED_CACHE.pop(ek, None)

                pending_voices = mv_engine.detect_pending_voice_bubbles(res_chat, img_wechat, layout, chat_bubbles, scale=scale)
                for vc in pending_voices:
                    v_key = (current_active_target, int(vc["cy"] // 25), vc["duration"])
                    if v_key in VOICE_CONVERTED_CACHE:
                        continue
                    VOICE_CONVERTED_CACHE[v_key] = now_v
                    ok_v = mv_engine.trigger_voice_to_text_safe(hwnd, vc, ocr_engine, grab_wechat_window, log, scale=scale)
                    if ok_v:
                        reset_scan_caches(chat_only=True)
                        return
            except Exception as e:
                log(f"⚠️ [语音识别异常，已跳过] {e}")

        pending_bubbles, combined_text = extract_pending_incoming_messages(chat_bubbles) if chat_bubbles else ([], "")
        pending_images = []
        if mv_engine is not None and enable_image_vision:
            try:
                pending_images = mv_engine.detect_pending_image_bubbles(img_wechat, layout, res_chat, chat_bubbles)
                if pending_images and pending_bubbles:
                    # 屏蔽落入图片/截图内部的零碎 OCR 文字，交给视觉模型整体看图
                    pending_bubbles = mv_engine.filter_text_bubbles_overlapping_images(pending_bubbles, pending_images)
                    combined_text = "，".join(b["text"].strip() for b in pending_bubbles if b["text"].strip())
            except Exception as e:
                log(f"⚠️ [图片检测异常，已降级纯文本] {e}")
                pending_images = []

        # 若微信语音转文字失败提示出现在消息里，转为自然对话提示
        if combined_text and mv_engine is not None and any(h in combined_text for h in mv_engine.VOICE_FAIL_HINTS):
            combined_text = "（好友发来一段语音但系统无法识别语音内容，请用主人自然口语礼貌告诉对方刚那条语音没听清、让打字说一下）"

        has_pending_msg = bool((pending_bubbles and combined_text) or pending_images)
        # 🔥 第一道铁闸：只要当前好友有未回复新消息（文字或图片），绝对锁定在当前窗口就地秒回！
        if has_pending_msg:
            def _make_sig(p_bubbles, c_text, p_imgs, all_b_cnt):
                if p_imgs:
                    img_hashes = tuple(im["img_hash"] for im in p_imgs)
                    ys = ([int(p_bubbles[-1]["last_y"])] if p_bubbles else [0]) + [int(im["last_y"]) for im in p_imgs]
                    last_y_val = max(ys)
                    return ("IMG", current_active_target, c_text, img_hashes, last_y_val)
                return (current_active_target, c_text, int(p_bubbles[-1]["last_y"]), all_b_cnt)

            current_sig = _make_sig(pending_bubbles, combined_text, pending_images, len(chat_bubbles))
            if LAST_PROCESSED_SIGNATURE.get(current_active_target) != current_sig:
                gen_entry = GEN_FAIL_RETRY.get(current_sig)
                if isinstance(gen_entry, tuple) and len(gen_entry) >= 2 and time.time() < gen_entry[1]:
                    return

                # 🌟 极速动态像素沉降判定 (Dynamic Pixel Settling):
                # 短暂等待 0.35 秒 (人类打字发句最小停顿)，若右侧气泡像素无变动，立即判定发送完毕直接交由 AI！
                # 若检测到右侧像素哈希发生改变（连发新气泡、主人手动回复或用户切窗），重新校验并增量聚合！
                time.sleep(0.35)
                img_latest, _, _ = grab_wechat_window(hwnd)
                if img_latest:
                    latest_arr = np.array(img_latest)
                    if latest_arr.shape[:2] != (H, W):
                        # 沉降期间窗口尺寸变动，本轮安全跳过由下轮按新尺寸重扫
                        reset_scan_caches(chat_only=False)
                        return
                    latest_patch = latest_arr[crop_y1:crop_y2, crop_x1:crop_x2]
                    new_chat_hash = hashlib.md5(latest_patch.tobytes()).hexdigest()
                    if new_chat_hash != curr_chat_hash:
                        time.sleep(0.15) # 等待微信 Qt5 文字渲染排版彻底完成
                        img_settled, _, st_scale = grab_wechat_window(hwnd)
                        if img_settled:
                            st_W, st_H = img_settled.size
                            layout_lat = compute_wechat_layout(st_W, st_H, img_settled, scale=st_scale)
                            rois_lat = get_wechat_roi_boxes(layout_lat)
                            # 沉降后复核顶栏标题，防止沉降期间切窗串话
                            res_hdr_lat = ocr_crop_roi(img_settled, rois_lat["header"], max_w=1400)
                            settled_title = extract_active_chat_title(res_hdr_lat, layout_lat)
                            if settled_title:
                                if is_group_chat_name(settled_title) or not is_name_matched_strict(settled_title, [current_active_target], is_header=True)[0]:
                                    log(f"🛑 [沉降期切窗熔断] 检测到窗口已切换至【{settled_title}】，取消原【{current_active_target}】回复。")
                                    reset_scan_caches(chat_only=False)
                                    return

                            res_lat = ocr_crop_roi(img_settled, rois_lat["chat"], max_w=None)
                            chat_bubbles_lat = parse_chat_bubbles_chromatic(
                                res_lat, img_settled, layout_lat, ignored_keywords,
                                skip_voice_duration=True
                            )
                            pending_lat, combined_lat = extract_pending_incoming_messages(chat_bubbles_lat) if chat_bubbles_lat else ([], "")
                            imgs_lat = []
                            if mv_engine is not None and enable_image_vision:
                                try:
                                    imgs_lat = mv_engine.detect_pending_image_bubbles(img_settled, layout_lat, res_lat, chat_bubbles_lat)
                                    if imgs_lat and pending_lat:
                                        pending_lat = mv_engine.filter_text_bubbles_overlapping_images(pending_lat, imgs_lat)
                                        combined_lat = "，".join(b["text"].strip() for b in pending_lat if b["text"].strip())
                                except Exception:
                                    imgs_lat = []
                            if not ((pending_lat and combined_lat) or imgs_lat):
                                # 沉降期间主人已手动回复或对方撤回，立即终止绝不强发 AI 回复
                                log(f"✋ [沉降期跳过] 检测到【{current_active_target}】当前已无待回复消息（可能已手动回复），取消自动发送。")
                                reset_scan_caches(chat_only=True)
                                return
                            if combined_lat and mv_engine is not None and any(h in combined_lat for h in mv_engine.VOICE_FAIL_HINTS):
                                combined_lat = "（好友发来一段语音但系统无法识别语音内容，请用主人自然口语礼貌告诉对方刚那条语音没听清、让打字说一下）"
                            pending_bubbles = pending_lat
                            combined_text = combined_lat
                            pending_images = imgs_lat
                            current_sig = _make_sig(pending_bubbles, combined_text, pending_images, len(chat_bubbles_lat))
                            if LAST_PROCESSED_SIGNATURE.get(current_active_target) == current_sig:
                                return
                            gen_entry_lat = GEN_FAIL_RETRY.get(current_sig)
                            if isinstance(gen_entry_lat, tuple) and len(gen_entry_lat) >= 2 and time.time() < gen_entry_lat[1]:
                                return
                        
                if pending_images and combined_text:
                    log(f"\n📩 [当前会话锁定·图文聚合] 收到好友【{current_active_target}】消息({len(pending_bubbles)}条文字 + {len(pending_images)}张图片): \"{combined_text}\"")
                elif pending_images:
                    log(f"\n🖼️ [当前会话锁定·图片识别] 收到好友【{current_active_target}】发来的 {len(pending_images)} 张图片/表情包")
                else:
                    log(f"\n📩 [当前会话锁定·连发聚合] 收到当前好友【{current_active_target}】新消息({len(pending_bubbles)}条): \"{combined_text}\"")
                ai_reply = generate_ai_reply(current_active_target, combined_text, images=pending_images)
                if ai_reply:
                    GEN_FAIL_RETRY.pop(current_sig, None)
                    prefix = cfg.get("reply_prefix", "") if cfg.get("include_prefix", False) else ""
                    final_reply = f"{prefix}{ai_reply}"
                    
                    # 拟人打字思考延迟 (防高频回复)
                    reply_delay = cfg_float(cfg, "reply_delay_seconds", 0.0)
                    if reply_delay > 0:
                        time.sleep(reply_delay)
                        
                    # 执行发送
                    success = send_reply_instant(hwnd, rect, layout, current_active_target, final_reply)
                    if success:
                        record_conversation_turn(current_active_target, combined_text, pending_images, ai_reply)
                        _lru_set(LAST_PROCESSED_SIGNATURE, current_active_target, current_sig)
                        SEND_FAIL_RETRY.pop(current_sig, None)
                    else:
                        prev_entry = SEND_FAIL_RETRY.get(current_sig)
                        prev_cnt = prev_entry[0] if isinstance(prev_entry, tuple) else int(prev_entry or 0)
                        fail_count = prev_cnt + 1
                        SEND_FAIL_RETRY[current_sig] = (fail_count, time.time())
                        if fail_count >= 2:
                            # 连续 2 次发送脱靶（如微信窗口遮挡或最小化），锁定签名放弃以防重试风暴无限消耗 API 额度
                            _lru_set(LAST_PROCESSED_SIGNATURE, current_active_target, current_sig)
                            SEND_FAIL_RETRY.pop(current_sig, None)
                            log(f"🚫 [重试超限熔断] 好友【{current_active_target}】消息连续 2 次发送脱靶，已放弃该条回复以防死循环。")
                        else:
                            log(f"⚠️ [发送脱靶记录] 好友【{current_active_target}】第 {fail_count} 次发送未成，将在下个心跳周期进行 1 次补偿重试。")
                else:
                    now_fail = time.time()
                    if _LAST_GEN_ERROR_KIND == "no_key":
                        # 未配置 API Key 时不永久锁死签名，冷却 10 秒等待用户热补填 Key 后自动恢复
                        GEN_FAIL_RETRY[current_sig] = (0, now_fail + 10.0, now_fail)
                    else:
                        prev_g = GEN_FAIL_RETRY.get(current_sig)
                        prev_cnt = prev_g[0] if isinstance(prev_g, tuple) else 0
                        fail_cnt = prev_cnt + 1
                        if fail_cnt >= 3:
                            _lru_set(LAST_PROCESSED_SIGNATURE, current_active_target, current_sig)
                            GEN_FAIL_RETRY.pop(current_sig, None)
                            log(f"🚫 [AI生成超限熔断] 好友【{current_active_target}】消息连续 3 次请求模型失败，已登记签名防空转。")
                        else:
                            backoff = 5.0 if fail_cnt == 1 else 15.0
                            GEN_FAIL_RETRY[current_sig] = (fail_cnt, now_fail + backoff, now_fail)
                            log(f"⚠️ [AI生成重试排队] 好友【{current_active_target}】第 {fail_cnt}/3 次获取回复失败，将在 {int(backoff)} 秒后自动重试。")

                # 本次已处理新消息，返回结束本轮调度
                return

    # -------------------------------------------------------------------------
    # 协同通道 B: 只有确认当前会话已彻底回完(最新为我发出的绿底)，才极速切入其他白名单好友红点
    # -------------------------------------------------------------------------
    if red_badge_candidates:
        now_ts = time.time()
        valid_candidates = []
        for cand_y, cand_target in red_badge_candidates:
            if current_active_target and cand_target == current_active_target:
                continue
            if active_right_title and is_name_matched_strict(active_right_title, [cand_target], is_header=True)[0]:
                continue
            # 防空转冷却：若 3 秒内刚点击过该联系人且未产生新回复，跳过防死循环
            if cand_target in LAST_CLICKED_CANDIDATE_TIME and (now_ts - LAST_CLICKED_CANDIDATE_TIME[cand_target]) < 3.0:
                continue
            valid_candidates.append((cand_y, cand_target))
            
        if valid_candidates:
            cand_y, cand_target = valid_candidates[0]
            _lru_set(LAST_CLICKED_CANDIDATE_TIME, cand_target, now_ts)
            log(f"\n🔔 [当前已回完·极速切入] 发现白名单好友【{cand_target}】未读红点，正在锁定切入...")
            # 纯后台消息点击切换会话，不激活微信、不抢键盘焦点（离屏可用，与发送前纠偏同款点击）
            
            # 点击左侧联系人项目中心位置 (sidebar_w + 0.45*(chat_start_x - sidebar_w), cand_y)
            click_x = int(layout["sidebar_w"] + 0.45 * (layout["chat_start_x"] - layout["sidebar_w"]))
            post_click_client_point(hwnd, click_x, int(cand_y))
            time.sleep(0.35) # 充分等待 Qt5 引擎将右侧所有新消息气泡 100% 渲染绘制完成
            
            # 强制重置三轨像素哨兵与 ROI OCR 缓存，确保切入后下个周期 100% 触发新鲜识别
            reset_scan_caches(chat_only=False)
            
            # 消除函数递归，直接返回交由外层主循环自然调度，彻底杜绝调用栈累积与内存堆叠
            return

# =============================================================================
# 8. DAEMON MAIN LOOP
# =============================================================================
_BOT_MUTEX_HANDLE = None

def _acquire_single_instance_mutex():
    """基于工作目录哈希创建 Windows Named Mutex，防止同目录双开 Bot 进程互抢焦点与双发"""
    global _BOT_MUTEX_HANDLE
    try:
        dir_hash = hashlib.md5(os.path.normcase(os.path.abspath(BASE_DIR)).encode("utf-8")).hexdigest()[:12]
        mutex_name = f"Local\\WeChatAIBotDev_{dir_hash}"
        handle = kernel32.CreateMutexW(None, False, mutex_name)
        if handle and ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
            kernel32.CloseHandle(handle)
            return False
        _BOT_MUTEX_HANDLE = handle
        return True
    except Exception:
        return True

def main_loop():
    global _WECHAT_ICONIC_PAUSED
    if not _acquire_single_instance_mutex():
        log("⚠️ [单实例保护] 检测到当前目录已有一个微信 AI 自动回复守护进程在运行，本次重复启动已自动退出。")
        return
    try:
        with open(PID_FILE, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))
    except Exception:
        pass
        
    log("=" * 60)
    log("🚀 PC 微信真人拟真 AI 自动回复系统【左右双轨协同感知版】已启动")
    log("   左轨看板: 绿色激活项背景判定 + 宽容度红点巡检")
    log("   右轨微观: 顶栏标题交叉锚定 + 贴底气泡真彩流向分析")
    log("   协同仲裁: 三元协同指纹去重，绝不漏掉任何短消息与标点")
    log("=" * 60)
    
    while True:
        try:
            hwnd, ver = get_wechat_hwnd()
            if hwnd:
                scan_and_reply_wechat(hwnd)
            else:
                # 微信窗口被关闭/重开：重置暂停标记，避免下次恢复时状态错乱
                if _WECHAT_ICONIC_PAUSED:
                    _WECHAT_ICONIC_PAUSED = False
            cfg = load_config()
            interval = cfg_float(cfg, "check_interval_seconds", 0.8)
            time.sleep(interval)
        except Exception as e:
            log(f"⚠️ [主循环未捕获异常] {e}")
            time.sleep(1.0)

if __name__ == "__main__":
    main_loop()
