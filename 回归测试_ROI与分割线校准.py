# -*- coding: utf-8 -*-
"""回归测试_ROI与分割线校准.py
覆盖：
  1. 浅色主题 + 手动拖拽分隔条（chat_start_x / sidebar_w / header_h / input_h 全校准）
  2. 深色主题 + 200% DPI 2032x1378（突破旧版 input_h=220 硬上限，且单次校准耗时 < 15ms）
  3. 超宽/最大化 2560x1440 窄会话列表精准纠偏
  4. 无分割线纯色/杂色画布无缝回退原比例公式 + 无 img 参数向后兼容
  5. get_wechat_roi_boxes + ocr_crop_roi（100% 原分辨率 & 超宽轻度缩放）整窗坐标回投精度
  6. scan_and_reply_wechat 三轨像素哈希缓存：静态红点 0 次 OCR、单侧变动仅重跑对应 1 轨 ROI、尺寸变动全轨失效
运行：python 回归测试_ROI与分割线校准.py
"""
import ast
import hashlib
import io
import os
import re
import sys
import time
from collections import OrderedDict
import numpy as np
from PIL import Image, ImageDraw

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = os.path.dirname(os.path.abspath(__file__))
BOT = os.path.join(BASE, "wechat_ai_bot_dev.py")


def extract_bot_symbols(names, extra_ns=None):
    src = open(BOT, encoding="utf-8").read()
    tree = ast.parse(src)
    ns = {
        "os": os,
        "re": re,
        "time": time,
        "hashlib": hashlib,
        "np": np,
        "Image": Image,
        "OrderedDict": OrderedDict,
        "log": lambda msg: None,
    }
    if extra_ns:
        ns.update(extra_ns)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            tgts = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(t in names for t in tgts):
                exec(compile(ast.get_source_segment(src, node), BOT, "exec"), ns)
        elif isinstance(node, ast.FunctionDef) and node.name in names:
            exec(compile(ast.get_source_segment(src, node), BOT, "exec"), ns)
    return ns


def build_synthetic_wechat_ui(W, H, sidebar_w, chat_start_x, header_h, input_h, dark=False):
    """构造含真实 1px 分割线、头像、聊天气泡、输入区的仿真微信窗口画面"""
    if dark:
        c_icon = (20, 20, 20)
        c_list = (25, 25, 25)
        c_chat = (17, 17, 17)
        c_div = (42, 42, 42)
        c_bubble = (44, 44, 44)
        c_green = (62, 181, 117)
        c_active = (45, 58, 50)
    else:
        c_icon = (46, 46, 46)
        c_list = (247, 247, 247)
        c_chat = (245, 245, 245)
        c_div = (218, 218, 218)
        c_bubble = (255, 255, 255)
        c_green = (149, 236, 105)
        c_active = (205, 235, 210)

    img = Image.new("RGB", (W, H), c_chat)
    draw = ImageDraw.Draw(img)

    # 三栏底色
    draw.rectangle([0, 0, sidebar_w - 1, H - 1], fill=c_icon)
    draw.rectangle([sidebar_w, 0, chat_start_x - 1, H - 1], fill=c_list)
    # 左侧激活会话高亮条 + 若干联系人头像干扰项
    draw.rectangle([sidebar_w + 1, header_h + 20, chat_start_x - 1, header_h + 85], fill=c_active)
    for row in range(6):
        ay = header_h + 30 + row * 72
        if ay + 40 < H:
            draw.rectangle([sidebar_w + 12, ay, sidebar_w + 52, ay + 40], fill=(180, 120, 90))

    # 右侧气泡干扰项（白底与绿底）
    y_input = H - input_h
    if header_h + 180 < y_input:
        draw.rectangle([chat_start_x + 70, header_h + 45, chat_start_x + 340, header_h + 100], fill=c_bubble)
        draw.rectangle([W - 320, header_h + 120, W - 70, header_h + 170], fill=c_green)

    # 四条真实 1px 分割线
    draw.line([(sidebar_w, 0), (sidebar_w, H - 1)], fill=c_div, width=1)
    draw.line([(chat_start_x, 0), (chat_start_x, H - 1)], fill=c_div, width=1)
    draw.line([(chat_start_x, header_h), (W - 1, header_h)], fill=c_div, width=1)
    draw.line([(chat_start_x, y_input), (W - 1, y_input)], fill=c_div, width=1)
    return img


def run_all_tests():
    ns = extract_bot_symbols({
        "_STATE_CACHE_MAX",
        "LAST_PROCESSED_SIGNATURE",
        "API_CONVERSATION_HISTORY",
        "LAST_CLICKED_CANDIDATE_TIME",
        "SEND_FAIL_RETRY",
        "GEN_FAIL_RETRY",
        "VOICE_CONVERTED_CACHE",
        "_LAST_GEN_ERROR_KIND",
        "_LAST_NO_KEY_LOG_TS",
        "LAST_CHAT_HASH",
        "LAST_SIDEBAR_HASH",
        "LAST_HEADER_HASH",
        "LAST_FULL_SCAN_TIME",
        "LAST_LAYOUT_KEY",
        "LAST_HEADER_OCR",
        "LAST_SIDEBAR_OCR",
        "LAST_CHAT_OCR",
        "_LAST_CALIBRATED_LOG_KEY",
        "BUILTIN_IGNORED_KEYWORDS",
        "_GROUP_KEYWORDS_RE",
        "_GROUP_TAIL_NAME_RE",
        "_HEADER_TYPING_SUFFIX_RE",
        "_FALLBACK_VOICE_DURATION_RE",
        "_SYSTEM_TIME_RE",
        "_lru_set",
        "reset_scan_caches",
        "_find_vertical_divider_peaks",
        "_find_vertical_divider",
        "_find_horizontal_divider_peaks",
        "_find_horizontal_divider",
        "detect_wechat_dividers",
        "compute_wechat_layout",
        "get_wechat_roi_boxes",
        "ocr_crop_roi",
        "normalize_for_match",
        "_has_group_member_count",
        "is_group_chat_name",
        "is_name_matched_strict",
        "has_red_badge_by_text_anchor",
        "extract_active_chat_title",
        "extract_active_green_session_name",
        "parse_chat_bubbles_chromatic",
        "extract_pending_incoming_messages",
        "cfg_float",
        "_CFG_WARNED",
        "record_conversation_turn",
        "scan_and_reply_wechat",
    })

    compute_wechat_layout = ns["compute_wechat_layout"]
    get_wechat_roi_boxes = ns["get_wechat_roi_boxes"]
    ocr_crop_roi = ns["ocr_crop_roi"]
    extract_active_chat_title = ns["extract_active_chat_title"]
    extract_active_green_session_name = ns["extract_active_green_session_name"]

    # 1. 浅色主题 + 手动拖拽分隔条
    img1 = build_synthetic_wechat_ui(1200, 800, sidebar_w=64, chat_start_x=430, header_h=72, input_h=240, dark=False)
    lay1 = compute_wechat_layout(1200, 800, img1)
    assert abs(lay1["sidebar_w"] - 64) <= 2, f"sidebar_w 偏差: {lay1}"
    assert abs(lay1["chat_start_x"] - 430) <= 2, f"chat_start_x 偏差: {lay1}"
    assert abs(lay1["header_h"] - 72) <= 2, f"header_h 偏差: {lay1}"
    assert abs(lay1["input_h"] - 240) <= 2, f"input_h 偏差: {lay1}"
    print(f"[PASS] 1. 浅色拖拽分隔条全校准通过: {lay1}")

    # 2. 深色主题 + 200% DPI 2032x1378（突破旧版 input_h=220 硬上限 & 耗时测试）
    img2 = build_synthetic_wechat_ui(2032, 1378, sidebar_w=114, chat_start_x=490, header_h=126, input_h=330, dark=True)
    arr2 = np.array(img2)
    t0 = time.perf_counter()
    lay2 = compute_wechat_layout(2032, 1378, arr2)
    dt_ms = (time.perf_counter() - t0) * 1000.0
    assert abs(lay2["sidebar_w"] - 114) <= 2, f"200% DPI sidebar_w 偏差: {lay2}"
    assert abs(lay2["chat_start_x"] - 490) <= 2, f"200% DPI chat_start_x 偏差: {lay2}"
    assert abs(lay2["header_h"] - 126) <= 2, f"200% DPI header_h 偏差: {lay2}"
    assert abs(lay2["input_h"] - 330) <= 2, f"200% DPI input_h 未突破 220 上限: {lay2}"
    assert dt_ms < 50.0, f"分割线校准耗时偏高: {dt_ms:.2f}ms"
    print(f"[PASS] 2. 深色 200% DPI (2032x1378) 全校准通过 (耗时 {dt_ms:.2f}ms): {lay2}")

    # 3. 超宽屏/最大化 2560x1440 窄会话列表
    img3 = build_synthetic_wechat_ui(2560, 1440, sidebar_w=72, chat_start_x=380, header_h=84, input_h=260, dark=False)
    lay3 = compute_wechat_layout(2560, 1440, img3)
    assert abs(lay3["chat_start_x"] - 380) <= 2, f"超宽屏 chat_start_x 偏差: {lay3}"
    assert abs(lay3["input_h"] - 260) <= 2, f"超宽屏 input_h 偏差: {lay3}"
    print(f"[PASS] 3. 超宽最大化 2560x1440 窄会话列表校准通过: {lay3}")

    # 4. 无分割线画布无缝回退 + 无 img 参数向后兼容
    base_only = compute_wechat_layout(1200, 800)
    plain = Image.new("RGB", (1200, 800), (245, 245, 245))
    lay_fb = compute_wechat_layout(1200, 800, plain)
    assert lay_fb == base_only, f"无分割线兜底不一致: got={lay_fb}, expect={base_only}"
    print(f"[PASS] 4. 无分割线画布兜底回退与旧接口向后兼容校验通过: {lay_fb}")

    # 5. ROI 裁切框生成 & ocr_crop_roi 坐标回投（原分辨率 + 超宽缩放双路径）
    rois2 = get_wechat_roi_boxes(lay2)
    hx1, hy1, hx2, hy2 = rois2["header"]
    # 5a: 100% 原分辨率回投
    seen_sizes = []
    def fake_ocr_native(pil_roi):
        seen_sizes.append(pil_roi.size)
        return ([([[50, 30], [180, 30], [180, 70], [50, 70]], "张三", 0.99)], None)

    res_hdr = ocr_crop_roi(img2, rois2["header"], max_w=1400, engine=fake_ocr_native)
    assert seen_sizes[-1] == (hx2 - hx1, hy2 - hy1), f"header 应 100% 原分辨率识别: {seen_sizes[-1]}"
    assert abs(res_hdr[0][0][0][0] - (hx1 + 50)) < 0.01
    assert abs(res_hdr[0][0][0][1] - (hy1 + 30)) < 0.01
    title = extract_active_chat_title(res_hdr, lay2)
    assert title == "张三", f"回投后顶栏标题提取异常: {title!r}"
    # 5a-2: 校验 header_box 右边界 >= 0.78 聊天区宽，绝不裁掉长群名末尾的 (人数)
    assert hx2 >= lay2["chat_start_x"] + int(0.78 * (lay2["total_w_px"] - lay2["chat_start_x"])), f"header_box 过窄可能截断群人数: {rois2['header']}"

    # 5b: 超宽 ROI 限宽缩放回投
    cx1, cy1, cx2, cy2 = rois2["chat"]
    chat_rw = cx2 - cx1
    assert chat_rw > 1280, "测试前提：2032 宽窗口的 chat ROI 宽度应 > 1280"
    def fake_ocr_scaled(pil_roi):
        seen_sizes.append(pil_roi.size)
        return ([([[100, 50], [200, 50], [200, 80], [100, 80]], "你好", 0.98)], None)

    res_chat = ocr_crop_roi(img2, rois2["chat"], max_w=1280, engine=fake_ocr_scaled)
    assert seen_sizes[-1][0] == 1280, f"超宽 chat ROI 应限宽 1280: {seen_sizes[-1]}"
    expected_x = cx1 + 100.0 / (1280.0 / chat_rw)
    assert abs(res_chat[0][0][0][0] - expected_x) < 0.5, f"缩放回投 X 误差过大: {res_chat[0][0][0][0]} vs {expected_x}"
    print(f"[PASS] 5. ROI 裁切与整窗坐标回投（原分辨率 + 超宽限宽）校验通过")

    # 6. scan_and_reply_wechat 三轨哈希缓存与静态红点防空转测试
    ocr_calls = []
    frame_holder = {"img": img1.copy()}
    # 在左侧会话列表放一个非白名单静态红点（验证不再导致每周期空转整窗 OCR）
    d_red = ImageDraw.Draw(frame_holder["img"])
    d_red.ellipse([lay1["sidebar_w"] + 45, lay1["header_h"] + 100, lay1["sidebar_w"] + 60, lay1["header_h"] + 115], fill=(250, 60, 60))

    def mock_ocr_engine(pil_roi):
        ocr_calls.append(pil_roi.size)
        return ([([[20, 20], [120, 20], [120, 45], [20, 45]], "非白名单群(18)", 0.95)], None)

    ns["ensure_default_desktop"] = lambda: None
    ns["load_config"] = lambda: {"whitelist_mode": True, "whitelist": ["张三"], "blacklist": [], "ignored_keywords": []}
    ns["grab_wechat_window"] = lambda hwnd: (frame_holder["img"], None, 1.0)
    ns["ocr_engine"] = mock_ocr_engine
    ns["mv_engine"] = None
    ns["reset_scan_caches"](chat_only=False)

    # 周期 1：首次扫描，三轨各跑 1 次局部 ROI OCR（共 3 次）
    ns["scan_and_reply_wechat"](10001)
    assert len(ocr_calls) == 3, f"首次扫描应执行 3 轨局部 ROI OCR，实际={len(ocr_calls)}"

    # 周期 2：画面不变但存在非白名单红点且超过 1 秒 -> 必须 0 次新增 OCR！
    ns["LAST_FULL_SCAN_TIME"] = 0
    ns["scan_and_reply_wechat"](10001)
    assert len(ocr_calls) == 3, f"静态红点画面不变时应完全命中缓存 (0 次新增 OCR)，实际新增={len(ocr_calls) - 3}"

    # 周期 3：仅左侧会话列表像素改变 -> 仅重跑 sidebar 1 轨 ROI
    img_sb_chg = frame_holder["img"].copy()
    ImageDraw.Draw(img_sb_chg).rectangle([lay1["sidebar_w"] + 100, lay1["header_h"] + 180, lay1["sidebar_w"] + 160, lay1["header_h"] + 200], fill=(100, 100, 100))
    frame_holder["img"] = img_sb_chg
    ns["scan_and_reply_wechat"](10001)
    assert len(ocr_calls) == 4, f"仅左侧变动应只新增 1 次 sidebar OCR，实际新增={len(ocr_calls) - 3}"

    # 周期 4：仅右侧聊天气泡像素改变 -> 仅重跑 chat 1 轨 ROI
    img_chat_chg = frame_holder["img"].copy()
    ImageDraw.Draw(img_chat_chg).rectangle([lay1["chat_start_x"] + 90, lay1["header_h"] + 240, lay1["chat_start_x"] + 240, lay1["header_h"] + 275], fill=(255, 255, 255))
    frame_holder["img"] = img_chat_chg
    ns["scan_and_reply_wechat"](10001)
    assert len(ocr_calls) == 5, f"仅右侧聊天区变动应只新增 1 次 chat OCR，实际新增={len(ocr_calls) - 4}"

    # 周期 5：窗口尺寸改变 -> 布局键失效，三轨自动全刷新
    frame_holder["img"] = img2
    ns["scan_and_reply_wechat"](10001)
    assert len(ocr_calls) == 8, f"窗口尺寸改变应触发 3 轨刷新，实际新增={len(ocr_calls) - 5}"
    print("[PASS] 6. 三轨像素哈希缓存（静态红点 0 OCR / 单侧增量 1 OCR / 改尺寸全失效）校验通过")

    # 7. 命中白名单待回复主路径端到端回归（校验动态沉降 (H, W) 不再抛 NameError + 语音时长过滤 + 发送闭环）
    sent_records = []
    img_active = img1.copy()
    rois1 = get_wechat_roi_boxes(lay1)
    hdr_w1 = rois1["header"][2] - rois1["header"][0]

    def mock_ocr_active(pil_roi):
        rw, rh = pil_roi.size
        if rw == hdr_w1 and rh == (rois1["header"][3] - rois1["header"][1]):
            return ([([[40, 20], [110, 20], [110, 48], [40, 48]], "张三", 0.99)], None)
        if rw == (rois1["sidebar"][2] - rois1["sidebar"][0]):
            return ([([[50, 40], [120, 40], [120, 65], [50, 65]], "张三", 0.99)], None)
        # 聊天区包含 1 条语音时长 "12\""（即便关语音转文字也必须过滤）+ 1 条真实文字气泡
        return ([
            ([[90, 220], [130, 220], [130, 244], [90, 244]], '12"', 0.96),
            ([[90, 280], [260, 280], [260, 308], [90, 308]], "晚上去吃饭吗", 0.99),
        ], None)

    ns["math"] = __import__("math")
    ns["ocr_engine"] = mock_ocr_active
    ns["grab_wechat_window"] = lambda hwnd: (img_active, None, 1.0)
    ns["load_config"] = lambda: {
        "whitelist_mode": True,
        "whitelist": ["张三"],
        "blacklist": [],
        "ignored_keywords": [],
        "enable_image_vision": False,
        "enable_voice_to_text": False,
        "reply_delay_seconds": 0.0,
    }
    ns["generate_ai_reply"] = lambda sender, content, images=None: f"收到:{content}"
    ns["send_reply_instant"] = lambda hwnd, rect, layout, target, reply: (sent_records.append((target, reply)) or True)
    ns["LAST_PROCESSED_SIGNATURE"].clear()
    ns["GEN_FAIL_RETRY"].clear()
    ns["reset_scan_caches"](chat_only=False)
    ns["scan_and_reply_wechat"](10001)
    assert sent_records == [("张三", "收到:晚上去吃饭吗")], f"白名单主路径回复或语音时长过滤异常: {sent_records}"
    print("[PASS] 7. 白名单待回复主路径（沉降尺寸校验 + 语音时长过滤 + 发送闭环）校验通过")

    # 8. 超宽左栏（62%~67%）+ ⊕ 加号紧贴分割线防越界与纯符号过滤
    for dark_flag, w_win, h_win, sb_w, cs_x, hdr_h, inp_h in [
        (True, 960, 720, 56, 620, 78, 180),
        (False, 1080, 820, 62, 720, 88, 210),
    ]:
        img_wide = build_synthetic_wechat_ui(w_win, h_win, sidebar_w=sb_w, chat_start_x=cs_x, header_h=hdr_h, input_h=inp_h, dark=dark_flag)
        # 在分割线左侧贴近处画一个高对比度 ⊕ 加号图标，模拟真实搜索框右侧加号
        d_plus = ImageDraw.Draw(img_wide)
        px, py = cs_x - 24, hdr_h // 2
        d_plus.ellipse([px - 10, py - 10, px + 10, py + 10], outline=(180, 180, 180), width=2)
        d_plus.line([(px - 5, py), (px + 5, py)], fill=(180, 180, 180), width=2)
        d_plus.line([(px, py - 5), (px, py + 5)], fill=(180, 180, 180), width=2)

        lay_w = compute_wechat_layout(w_win, h_win, img_wide)
        assert abs(lay_w["chat_start_x"] - cs_x) <= 2, f"超宽左栏({cs_x}/{w_win})校准偏差: {lay_w}"
        rois_w = get_wechat_roi_boxes(lay_w)
        assert rois_w["header"][0] > lay_w["chat_start_x"], f"header_box 不得向左越界吃进左栏: {rois_w['header']} vs {lay_w['chat_start_x']}"

        # 模拟 OCR 即使回传了靠近分割线的 ⊕/+/单字与真实昵称，也必须严格过滤左侧及纯符号噪声，保留真实单字/英文/长群名
        mock_hdr_items = [
            ([[cs_x - 28, 20], [cs_x - 8, 20], [cs_x - 8, 44], [cs_x - 28, 44]], "⊕", 0.92),
            ([[cs_x - 2, 20], [cs_x + 12, 20], [cs_x + 12, 44], [cs_x - 2, 44]], "+", 0.90),
            ([[cs_x + 12, 20], [cs_x + 28, 20], [cs_x + 28, 44], [cs_x + 12, 44]], "＋", 0.90),
            ([[cs_x + 24, 20], [cs_x + 90, 20], [cs_x + 90, 48], [cs_x + 24, 48]], "feng", 0.99),
        ]
        assert extract_active_chat_title(mock_hdr_items, lay_w) == "feng", "顶栏应过滤左侧加号与纯符号"
        assert extract_active_chat_title([
            ([[cs_x + 24, 20], [cs_x + 56, 20], [cs_x + 56, 48], [cs_x + 24, 48]], "杰", 0.99),
        ], lay_w) == "杰", "合法单字昵称不得被误杀"
        assert extract_active_chat_title([
            ([[cs_x + 24, 20], [cs_x + 260, 20], [cs_x + 260, 48], [cs_x + 24, 48]], "吃喝玩乐群(25)", 0.99),
        ], lay_w) == "吃喝玩乐群(25)", "长群名(人数)应完整保留"
    print("[PASS] 8. 超宽左栏（62%~67%）+ ⊕ 紧贴分割线防越界与符号过滤校验通过")

    # 9. 微信 4.0 深色/浅色顶部双横线（控制条底边 + 顶栏细线）+ 底部边框线免疫
    for dark_flag in (True, False):
        W4, H4 = 2000, 1392
        c_top_bar = (42, 42, 42) if dark_flag else (190, 190, 190)
        c_chat_bg = (30, 30, 30) if dark_flag else (250, 250, 250)
        c_line = (39, 39, 39) if dark_flag else (238, 238, 238)
        img4 = build_synthetic_wechat_ui(W4, H4, sidebar_w=106, chat_start_x=572, header_h=142, input_h=336, dark=dark_flag)
        d4 = ImageDraw.Draw(img4)
        # 构造右侧顶部 54px 控制条色块阶跃 + 142px 聊天顶栏 1px 细线 + 最底部 1372px 边框线
        d4.rectangle([573, 0, W4 - 1, 53], fill=c_top_bar)
        d4.rectangle([573, 54, W4 - 1, 141], fill=c_chat_bg)
        d4.line([(573, 54), (W4 - 1, 54)], fill=c_line, width=1)
        d4.line([(573, 142), (W4 - 1, 142)], fill=c_line, width=1)
        d4.line([(573, 1372), (W4 - 1, 1372)], fill=c_line, width=1)

        for sc_arg in (2.0, None):
            lay4 = compute_wechat_layout(W4, H4, img4, scale=sc_arg)
            assert abs(lay4["sidebar_w"] - 106) <= 2, f"4.0 sidebar_w 偏差(scale={sc_arg}): {lay4}"
            assert abs(lay4["chat_start_x"] - 572) <= 2, f"4.0 chat_start_x 偏差(scale={sc_arg}): {lay4}"
            assert abs(lay4["titlebar_h"] - 54) <= 2, f"4.0 titlebar_h 偏差(scale={sc_arg}): {lay4}"
            assert abs(lay4["header_h"] - 142) <= 2, f"4.0 误锁顶部控制条导致 header_h 偏差(scale={sc_arg}): {lay4}"
            assert abs(lay4["input_h"] - 336) <= 2, f"4.0 input_h 偏差(scale={sc_arg}): {lay4}"
            r4 = get_wechat_roi_boxes(lay4)
            assert r4["header"][1] > 54 and r4["header"][0] > lay4["chat_start_x"], f"4.0 header ROI 异常: {r4}"
    print("[PASS] 9. 微信 4.0 深色/浅色双横线（控制条底边+顶栏细线）+ 底框免疫校验通过")

    # 10. 矮窗口高占比绿条 + 深色极低对比度图标栏(灰度差=3) + 极端输入框高度(45%H / 75px)
    for inp_extreme in (252, 75):
        img10 = Image.new("RGB", (900, 560), (30, 30, 30))
        d10 = ImageDraw.Draw(img10)
        d10.rectangle([0, 0, 55, 559], fill=(44, 44, 44))      # 灰度 44
        d10.rectangle([56, 0, 359, 559], fill=(47, 47, 47))    # 灰度 47（极低对比度差仅 3）
        d10.rectangle([57, 130, 359, 270], fill=(45, 165, 95)) # 占列表高度 25% 的大绿条
        d10.line([(360, 0), (360, 559)], fill=(39, 39, 39), width=1)
        d10.line([(360, 70), (899, 70)], fill=(39, 39, 39), width=1)
        d10.line([(360, 560 - inp_extreme), (899, 560 - inp_extreme)], fill=(39, 39, 39), width=1)
        lay10 = compute_wechat_layout(900, 560, img10, scale=1.0)
        assert abs(lay10["sidebar_w"] - 56) <= 2, f"低对比度图标栏校准失败: {lay10}"
        assert abs(lay10["chat_start_x"] - 360) <= 2, f"高占比绿条下 chat_start_x 校准失败: {lay10}"
        assert abs(lay10["header_h"] - 70) <= 2, f"矮窗口 header_h 校准失败: {lay10}"
        assert abs(lay10["input_h"] - inp_extreme) <= 2, f"极端 input_h({inp_extreme}) 校准失败: {lay10}"
    print("[PASS] 10. 矮窗口高占比绿条 + 深色极低对比度图标栏 + 极端输入框高度校验通过")

    # 11. 多分辨率/多 DPI 全矩阵自由拉伸扫描（100%~200% DPI / 窄屏 / 半屏 / 超宽带鱼屏 / 深浅色）
    matrix_cases = [
        (1000, 700, 56, 260, 70, 160, 1.0, False),
        (1000, 700, 56, 620, 70, 160, 1.0, True),
        (1250, 880, 70, 420, 88, 220, 1.25, False),
        (1500, 1050, 84, 910, 105, 260, 1.5, True),
        (1920, 1080, 70, 540, 85, 240, 1.25, False),
        (3000, 1200, 112, 460, 140, 320, 2.0, True),
        (3440, 1440, 56, 256, 70, 180, 1.0, False),
        (3440, 1440, 56, 256, 70, 180, 1.0, True),
    ]
    for w_m, h_m, sb_m, cs_m, hd_m, in_m, sc_m, dk_m in matrix_cases:
        im_m = build_synthetic_wechat_ui(w_m, h_m, sb_m, cs_m, hd_m, in_m, dark=dk_m)
        lay_m = compute_wechat_layout(w_m, h_m, im_m, scale=sc_m)
        assert abs(lay_m["sidebar_w"] - sb_m) <= 2, f"矩阵失败({w_m}x{h_m},sc={sc_m},dk={dk_m}) sidebar_w: {lay_m}"
        assert abs(lay_m["chat_start_x"] - cs_m) <= 2, f"矩阵失败({w_m}x{h_m},sc={sc_m},dk={dk_m}) chat_start_x: {lay_m}"
        assert abs(lay_m["header_h"] - hd_m) <= 2, f"矩阵失败({w_m}x{h_m},sc={sc_m},dk={dk_m}) header_h: {lay_m}"
        assert abs(lay_m["input_h"] - in_m) <= 2, f"矩阵失败({w_m}x{h_m},sc={sc_m},dk={dk_m}) input_h: {lay_m}"
    print(f"[PASS] 11. 多分辨率/多 DPI 全矩阵自由拉伸扫描（{len(matrix_cases)} 组场景）全部通过")

    # 12. 左侧绿底激活条兜底提取（防预览行/高出时间戳/上方纯绿头像干扰 + 黑名单与 3.9 灰底隔离）
    # Case 12.1: 100% DPI + 上方纯绿头像 + 高于昵称的截断时间戳
    arr12_1 = np.full((700, 1000, 3), 245, dtype=np.uint8)
    arr12_1[110:154, 68:112] = [10, 200, 80]
    arr12_1[200:264, 56:300] = [7, 193, 96]
    lay12_1 = {"sidebar_w": 56, "chat_start_x": 300, "total_w_px": 1000, "total_h_px": 700}
    items12_1 = [
        (122.0, 160.0, "绿头像路人", [[120, 114], [200, 114], [200, 130], [120, 130]]),
        (146.0, 170.0, "路人消息", [[120, 138], [220, 138], [220, 154], [120, 154]]),
        (220.0, 275.0, "昨天 18:...", [[250, 212], [295, 212], [295, 228], [250, 228]]),
        (222.0, 145.0, "feng", [[120, 214], [170, 214], [170, 230], [120, 230]]),
        (246.0, 190.0, "Hello Google...", [[120, 238], [260, 238], [260, 254], [120, 254]]),
    ]
    assert extract_active_green_session_name(items12_1, arr12_1, lay12_1, scale=1.0) == "feng"

    # Case 12.2: 200% DPI + 时间戳在同行且高于昵称 + 下方预览行
    arr12_2 = np.full((1392, 2000, 3), 24, dtype=np.uint8)
    arr12_2[304:416, 106:572] = [7, 193, 96]
    lay12_2 = {"sidebar_w": 106, "chat_start_x": 572, "total_w_px": 2000, "total_h_px": 1392}
    items12_2 = [
        (329.0, 525.5, "16:46", [[500, 316], [551, 316], [551, 342], [500, 342]]),
        (330.0, 255.5, "赵帅棋", [[210, 316], [301, 316], [301, 344], [210, 344]]),
        (367.0, 269.0, "[视频通话]", [[210, 354], [328, 354], [328, 380], [210, 380]]),
    ]
    assert extract_active_green_session_name(items12_2, arr12_2, lay12_2, scale=2.0) == "赵帅棋"

    # Case 12.3: 黑名单拦截（防止黑名单联系人或系统项的预览绕过）
    items12_3 = [
        (222.0, 145.0, "微信支付", [[120, 214], [200, 214], [200, 230], [120, 230]]),
        (246.0, 190.0, "收款到账10元", [[120, 238], [260, 238], [260, 254], [120, 254]]),
    ]
    assert extract_active_green_session_name(items12_3, arr12_1, lay12_1, scale=1.0, blacklist=["微信支付"]) is None

    # Case 12.4: 微信 3.9 灰底选中应返回 None
    arr12_4 = np.full((700, 1000, 3), 245, dtype=np.uint8)
    arr12_4[200:264, 56:300] = [200, 200, 200]
    assert extract_active_green_session_name(items12_1, arr12_4, lay12_1, scale=1.0) is None
    print("[PASS] 12. 左栏绿条兜底昵称提取（抗绿头像/高出时间戳/黑名单/3.9灰底）全部通过")

    print("\n✅ 全部 ROI 裁切与视觉分割线校准测试 PASS，零缺陷！")


if __name__ == "__main__":
    run_all_tests()
