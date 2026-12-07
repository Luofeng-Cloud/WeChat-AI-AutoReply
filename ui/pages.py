"""Fluent Design sub-pages for the WeChat AI Auto-Reply Control Center."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QSizePolicy,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    BodyLabel,
    CaptionLabel,
    CardWidget,
    CheckBox,
    ComboBox,
    DoubleSpinBox,
    FluentIcon,
    IconWidget,
    IndeterminateProgressRing,
    LineEdit,
    ListWidget,
    PasswordLineEdit,
    PlainTextEdit,
    PrimaryPushButton,
    PushButton,
    ScrollArea,
    SpinBox,
    StrongBodyLabel,
    SubtitleLabel,
    SwitchButton,
    TableWidget,
    setCustomStyleSheet,
)


class HomePage(QWidget):
    """Dashboard page showing live status, quick actions, and streaming logs."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("homePage")

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 16, 24, 20)
        root.setSpacing(14)

        # Page header
        header = QVBoxLayout()
        header.setSpacing(2)
        header.addWidget(SubtitleLabel("控制台与实时监控", self))
        header.addWidget(
            CaptionLabel(
                "实时监测微信客户端连接、AI 后台守护进程与消息自动回复流水", self
            )
        )
        root.addLayout(header)

        # Status cards row
        status_row = QHBoxLayout()
        status_row.setSpacing(12)

        self.cardWx = CardWidget(self)
        wx_lay = QHBoxLayout(self.cardWx)
        wx_lay.setContentsMargins(16, 14, 16, 14)
        wx_lay.setSpacing(12)
        self.icoWx = IconWidget(FluentIcon.CHAT, self.cardWx)
        self.icoWx.setFixedSize(28, 28)
        wx_txt = QVBoxLayout()
        wx_txt.setSpacing(2)
        wx_txt.addWidget(StrongBodyLabel("微信客户端", self.cardWx))
        self.lblWxStatus = BodyLabel("⚪ 检测中...", self.cardWx)
        wx_txt.addWidget(self.lblWxStatus)
        wx_lay.addWidget(self.icoWx)
        wx_lay.addLayout(wx_txt, 1)

        self.cardBot = CardWidget(self)
        bot_lay = QHBoxLayout(self.cardBot)
        bot_lay.setContentsMargins(16, 14, 16, 14)
        bot_lay.setSpacing(12)
        self.icoBot = IconWidget(FluentIcon.ROBOT, self.cardBot)
        self.icoBot.setFixedSize(28, 28)
        bot_txt = QVBoxLayout()
        bot_txt.setSpacing(2)
        bot_txt.addWidget(StrongBodyLabel("AI 守护进程", self.cardBot))
        self.lblBotStatus = BodyLabel("⚪ 正在检测...", self.cardBot)
        bot_txt.addWidget(self.lblBotStatus)
        bot_lay.addWidget(self.icoBot)
        bot_lay.addLayout(bot_txt, 1)

        status_row.addWidget(self.cardWx, 1)
        status_row.addWidget(self.cardBot, 1)
        root.addLayout(status_row)

        # Action bar card
        action_card = CardWidget(self)
        act_lay = QHBoxLayout(action_card)
        act_lay.setContentsMargins(14, 12, 14, 12)
        act_lay.setSpacing(8)

        self.btnStart = PrimaryPushButton(FluentIcon.PLAY, "启动 AI 自动回复", action_card)
        self.btnStop = PushButton(FluentIcon.PAUSE, "停止守护", action_card)
        self.btnRestart = PushButton(FluentIcon.SYNC, "重启服务", action_card)
        self.btnHideWx = PushButton(FluentIcon.HIDE, "隐藏微信至离屏", action_card)
        self.btnShortcut = PushButton(FluentIcon.PIN, "生成桌面快捷方式", action_card)

        act_lay.addWidget(self.btnStart)
        act_lay.addWidget(self.btnStop)
        act_lay.addWidget(self.btnRestart)
        act_lay.addWidget(self.btnHideWx)
        act_lay.addStretch(1)
        act_lay.addWidget(self.btnShortcut)
        root.addWidget(action_card)

        # Log stream card
        log_card = CardWidget(self)
        log_lay = QVBoxLayout(log_card)
        log_lay.setContentsMargins(16, 14, 16, 14)
        log_lay.setSpacing(10)

        log_top = QHBoxLayout()
        log_top.setSpacing(8)
        log_title_box = QVBoxLayout()
        log_title_box.setSpacing(1)
        log_title_box.addWidget(StrongBodyLabel("实时运行日志", log_card))
        log_title_box.addWidget(
            CaptionLabel("实时记录未读红点捕获、好友消息与 AI 回复详情", log_card)
        )
        log_top.addLayout(log_title_box)
        log_top.addStretch(1)

        self.chkAutoScroll = CheckBox("自动滚动", log_card)
        self.chkAutoScroll.setChecked(True)
        self.btnOpenLog = PushButton(FluentIcon.DOCUMENT, "打开日志文件", log_card)
        self.btnClearLog = PushButton(FluentIcon.DELETE, "清空日志", log_card)

        log_top.addWidget(self.chkAutoScroll)
        log_top.addWidget(self.btnOpenLog)
        log_top.addWidget(self.btnClearLog)
        log_lay.addLayout(log_top)

        self.txtLog = PlainTextEdit(log_card)
        self.txtLog.setReadOnly(True)
        self.txtLog.setMaximumBlockCount(3000)
        self.txtLog.setFont(QFont("Consolas", 9))
        log_qss_light = (
            "PlainTextEdit { background-color: #18181b; color: #e4e4e7; "
            "border: 1px solid rgba(0, 0, 0, 0.12); border-radius: 8px; padding: 8px; }"
        )
        log_qss_dark = (
            "PlainTextEdit { background-color: #18181b; color: #e4e4e7; "
            "border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 8px; padding: 8px; }"
        )
        setCustomStyleSheet(self.txtLog, log_qss_light, log_qss_dark)
        log_lay.addWidget(self.txtLog, 1)
        root.addWidget(log_card, 1)


class EnginePage(ScrollArea):
    """AI model API settings and reply behavior configuration page."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("enginePage")
        self.setWidgetResizable(True)

        container = QWidget(self)
        self.setWidget(container)
        self.enableTransparentBackground()

        root = QVBoxLayout(container)
        root.setContentsMargins(24, 16, 24, 24)
        root.setSpacing(14)

        # Header
        header = QVBoxLayout()
        header.setSpacing(2)
        header.addWidget(SubtitleLabel("AI 引擎与回复行为设置", container))
        header.addWidget(
            CaptionLabel(
                "兼容 OpenAI 标准协议（MiMo / DeepSeek / Kimi / GPT / Ollama 等），保存后后台热加载",
                container,
            )
        )
        root.addLayout(header)

        # Card 1: API settings
        api_card = CardWidget(container)
        api_lay = QVBoxLayout(api_card)
        api_lay.setContentsMargins(18, 16, 18, 16)
        api_lay.setSpacing(12)
        api_lay.addWidget(StrongBodyLabel("🌐 大模型通用 API 配置", api_card))

        row_base = QHBoxLayout()
        lbl_base = BodyLabel("API Base URL:", api_card)
        lbl_base.setFixedWidth(130)
        self.entApiBase = LineEdit(api_card)
        self.entApiBase.setPlaceholderText(
            "例如: https://api.xiaomimimo.com/v1 或 https://api.deepseek.com/v1"
        )
        self.entApiBase.setClearButtonEnabled(True)
        row_base.addWidget(lbl_base)
        row_base.addWidget(self.entApiBase, 1)
        api_lay.addLayout(row_base)

        row_key = QHBoxLayout()
        lbl_key = BodyLabel("API Key:", api_card)
        lbl_key.setFixedWidth(130)
        self.entApiKey = PasswordLineEdit(api_card)
        self.entApiKey.setPlaceholderText("输入您的 API Key（点击右侧眼睛图标可明文核对）")
        row_key.addWidget(lbl_key)
        row_key.addWidget(self.entApiKey, 1)
        api_lay.addLayout(row_key)

        row_model = QHBoxLayout()
        lbl_model = BodyLabel("模型 ID (Model):", api_card)
        lbl_model.setFixedWidth(130)
        self.entModel = LineEdit(api_card)
        self.entModel.setPlaceholderText("例如: mimo-v2.6-flash, deepseek-chat, gpt-4o-mini")
        self.entModel.setClearButtonEnabled(True)
        row_model.addWidget(lbl_model)
        row_model.addWidget(self.entModel, 1)
        api_lay.addLayout(row_model)

        row_temp = QHBoxLayout()
        lbl_temp = BodyLabel("采样温度 (Temp):", api_card)
        lbl_temp.setFixedWidth(130)
        self.spinTemp = DoubleSpinBox(api_card)
        self.spinTemp.setRange(0.0, 2.0)
        self.spinTemp.setSingleStep(0.1)
        self.spinTemp.setDecimals(2)
        self.spinTemp.setFixedWidth(130)
        row_temp.addWidget(lbl_temp)
        row_temp.addWidget(self.spinTemp)
        row_temp.addWidget(
            CaptionLabel("建议 0.6 ~ 0.8，越高越活泼有梗，越低越严谨稳定", api_card)
        )
        row_temp.addStretch(1)
        api_lay.addLayout(row_temp)

        root.addWidget(api_card)

        # Card 2: Reply format & multimodal behavior
        beh_card = CardWidget(container)
        beh_lay = QVBoxLayout(beh_card)
        beh_lay.setContentsMargins(18, 16, 18, 16)
        beh_lay.setSpacing(12)
        beh_lay.addWidget(StrongBodyLabel("⚡ 回复格式与拟人行为参数", beh_card))

        row_prefix = QHBoxLayout()
        self.swPrefix = SwitchButton(beh_card)
        self.swPrefix.setOffText("不添加前缀")
        self.swPrefix.setOnText("添加前缀标明 AI 回复")
        self.entPrefix = LineEdit(beh_card)
        self.entPrefix.setPlaceholderText("[AI自动回复] ")
        self.entPrefix.setFixedWidth(220)
        row_prefix.addWidget(self.swPrefix)
        row_prefix.addSpacing(12)
        row_prefix.addWidget(BodyLabel("前缀文本:", beh_card))
        row_prefix.addWidget(self.entPrefix)
        row_prefix.addStretch(1)
        beh_lay.addLayout(row_prefix)

        row_delay = QHBoxLayout()
        lbl_delay = BodyLabel("拟人回复延迟 (秒):", beh_card)
        lbl_delay.setFixedWidth(130)
        self.spinDelay = DoubleSpinBox(beh_card)
        self.spinDelay.setRange(0.0, 10.0)
        self.spinDelay.setSingleStep(0.5)
        self.spinDelay.setDecimals(1)
        self.spinDelay.setFixedWidth(130)
        row_delay.addWidget(lbl_delay)
        row_delay.addWidget(self.spinDelay)
        row_delay.addWidget(
            CaptionLabel("模拟真人打字思考时间，降低高频秒回机械感", beh_card)
        )
        row_delay.addStretch(1)
        beh_lay.addLayout(row_delay)

        row_interval = QHBoxLayout()
        lbl_interval = BodyLabel("后台巡检间隔 (秒):", beh_card)
        lbl_interval.setFixedWidth(130)
        self.spinInterval = DoubleSpinBox(beh_card)
        self.spinInterval.setRange(0.3, 5.0)
        self.spinInterval.setSingleStep(0.1)
        self.spinInterval.setDecimals(1)
        self.spinInterval.setFixedWidth(130)
        row_interval.addWidget(lbl_interval)
        row_interval.addWidget(self.spinInterval)
        row_interval.addWidget(
            CaptionLabel("控制扫描微信未读红点的周期，默认 0.8 秒", beh_card)
        )
        row_interval.addStretch(1)
        beh_lay.addLayout(row_interval)

        row_img = QHBoxLayout()
        self.swImgVision = SwitchButton(beh_card)
        self.swImgVision.setOffText("关闭")
        self.swImgVision.setOnText("开启")
        row_img.addWidget(self.swImgVision)
        row_img.addSpacing(10)
        row_img.addWidget(
            BodyLabel(
                "🖼️ 启用好友图片识别（自动裁图直传多模态模型，支持照片/表情包）",
                beh_card,
            )
        )
        row_img.addStretch(1)
        beh_lay.addLayout(row_img)

        row_voice = QHBoxLayout()
        self.swVoiceText = SwitchButton(beh_card)
        self.swVoiceText.setOffText("关闭")
        self.swVoiceText.setOnText("开启")
        row_voice.addWidget(self.swVoiceText)
        row_voice.addSpacing(10)
        row_voice.addWidget(
            BodyLabel(
                "🎙️ 启用好友语音自动转文字（安全触发微信「转文字」后识别回复）",
                beh_card,
            )
        )
        row_voice.addStretch(1)
        beh_lay.addLayout(row_voice)

        root.addWidget(beh_card)

        # Save button row
        save_row = QHBoxLayout()
        save_row.addStretch(1)
        self.btnSaveEngine = PrimaryPushButton(
            FluentIcon.SAVE, "保存所有配置并生效", container
        )
        save_row.addWidget(self.btnSaveEngine)
        root.addLayout(save_row)
        root.addStretch(1)


class PromptPage(ScrollArea):
    """System prompt presets and per-friend persona configuration page."""

    def __init__(self, presets: list[str], parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("promptPage")
        self.setWidgetResizable(True)

        container = QWidget(self)
        self.setWidget(container)
        self.enableTransparentBackground()

        root = QVBoxLayout(container)
        root.setContentsMargins(24, 16, 24, 24)
        root.setSpacing(14)

        header = QVBoxLayout()
        header.setSpacing(2)
        header.addWidget(SubtitleLabel("人设与指令 Prompt", container))
        header.addWidget(
            CaptionLabel(
                "选择预设人设或自由定制主指令，并支持为不同好友单独配置专属说话语气",
                container,
            )
        )
        root.addLayout(header)

        # Global prompt card
        prompt_card = CardWidget(container)
        p_lay = QVBoxLayout(prompt_card)
        p_lay.setContentsMargins(18, 16, 18, 16)
        p_lay.setSpacing(10)

        top_bar = QHBoxLayout()
        top_bar.addWidget(StrongBodyLabel("🎭 预设人设风格:", prompt_card))
        self.cboPresets = ComboBox(prompt_card)
        self.cboPresets.addItems(presets)
        self.cboPresets.setMinimumWidth(240)
        top_bar.addWidget(self.cboPresets)
        self.lblPromptChars = CaptionLabel("0 字", prompt_card)
        top_bar.addSpacing(8)
        top_bar.addWidget(self.lblPromptChars)
        top_bar.addStretch(1)
        self.btnSavePrompt = PrimaryPushButton(
            FluentIcon.SAVE, "保存人设 Prompt", prompt_card
        )
        top_bar.addWidget(self.btnSavePrompt)
        p_lay.addLayout(top_bar)

        p_lay.addWidget(
            CaptionLabel(
                "💡 选择上方预设后可直接在下方微调，修改后会自动归档到「✏️ 自由定制」防止切换覆盖。",
                prompt_card,
            )
        )

        self.txtPrompt = PlainTextEdit(prompt_card)
        self.txtPrompt.setMinimumHeight(175)
        p_lay.addWidget(self.txtPrompt)
        root.addWidget(prompt_card)

        # Per-friend persona card
        fp_card = CardWidget(container)
        fp_lay = QVBoxLayout(fp_card)
        fp_lay.setContentsMargins(18, 16, 18, 16)
        fp_lay.setSpacing(10)

        fp_top = QHBoxLayout()
        fp_title_box = QVBoxLayout()
        fp_title_box.setSpacing(2)
        fp_title_box.addWidget(
            StrongBodyLabel("✨ 千人千面 · 好友专属人设 (friend_personas)", fp_card)
        )
        fp_title_box.addWidget(
            CaptionLabel(
                "按好友备注名命中时优先覆盖上方全局风格；支持填「默认」作为未单独配置好友的兜底人设，保存即热生效",
                fp_card,
            )
        )
        fp_top.addLayout(fp_title_box)
        fp_top.addStretch(1)

        self.btnAddPersona = PushButton(FluentIcon.ADD, "新增", fp_card)
        self.btnEditPersona = PushButton(FluentIcon.EDIT, "编辑", fp_card)
        self.btnDelPersona = PushButton(FluentIcon.DELETE, "删除", fp_card)
        fp_top.addWidget(self.btnAddPersona)
        fp_top.addWidget(self.btnEditPersona)
        fp_top.addWidget(self.btnDelPersona)
        fp_lay.addLayout(fp_top)

        self.tblPersonas = TableWidget(fp_card)
        self.tblPersonas.setColumnCount(2)
        self.tblPersonas.setHorizontalHeaderLabels(["好友备注名", "专属人设描述"])
        self.tblPersonas.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tblPersonas.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tblPersonas.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tblPersonas.verticalHeader().setVisible(False)
        self.tblPersonas.setWordWrap(True)
        self.tblPersonas.setMinimumHeight(255)
        self.tblPersonas.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeToContents
        )
        self.tblPersonas.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.Stretch
        )
        fp_lay.addWidget(self.tblPersonas)
        root.addWidget(fp_card)
        root.addStretch(1)


class WhitelistPage(QWidget):
    """Whitelist and blacklist firewall management page."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("whitelistPage")

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 16, 24, 20)
        root.setSpacing(14)

        header = QVBoxLayout()
        header.setSpacing(2)
        header.addWidget(SubtitleLabel("白名单与防扰防火墙", self))
        header.addWidget(
            CaptionLabel(
                "严格控制允许触发 AI 回复的联系人，物理级隔离群聊、公众号与服务号", self
            )
        )
        root.addLayout(header)

        # Top mode toggle card
        mode_card = CardWidget(self)
        mode_lay = QVBoxLayout(mode_card)
        mode_lay.setContentsMargins(16, 12, 16, 12)
        mode_lay.setSpacing(6)

        self.swWlMode = SwitchButton(mode_card)
        self.swWlMode.setOffText("已关闭白名单模式（将回复所有单人好友，仅建议测试时使用）")
        self.swWlMode.setOnText("已开启白名单模式（仅回复下方白名单内的指定好友）")
        mode_lay.addWidget(self.swWlMode)

        warn_lbl = CaptionLabel(
            "⚠️ 安全提示：关闭白名单模式后将自动回复所有单人好友（群聊识别为启发式无法 100% 拦截），日常使用强烈建议保持开启。",
            mode_card,
        )
        warn_lbl.setTextColor("#c43e1c", "#ff9966")
        warn_lbl.setWordWrap(True)
        mode_lay.addWidget(warn_lbl)
        root.addWidget(mode_card)

        # Dual column lists
        cols = QHBoxLayout()
        cols.setSpacing(12)

        # Left: Whitelist
        wl_card = CardWidget(self)
        wl_lay = QVBoxLayout(wl_card)
        wl_lay.setContentsMargins(16, 14, 16, 14)
        wl_lay.setSpacing(10)
        wl_lay.addWidget(StrongBodyLabel("🟢 允许自动回复的好友白名单", wl_card))

        self.listWl = ListWidget(wl_card)
        wl_lay.addWidget(self.listWl, 1)

        wl_ctrl = QHBoxLayout()
        wl_ctrl.setSpacing(6)
        self.entAddWl = LineEdit(wl_card)
        self.entAddWl.setPlaceholderText("输入好友备注名，回车添加...")
        self.entAddWl.setClearButtonEnabled(True)
        self.btnAddWl = PrimaryPushButton(FluentIcon.ADD, "添加", wl_card)
        self.btnDelWl = PushButton(FluentIcon.DELETE, "删除", wl_card)
        wl_ctrl.addWidget(self.entAddWl, 1)
        wl_ctrl.addWidget(self.btnAddWl)
        wl_ctrl.addWidget(self.btnDelWl)
        wl_lay.addLayout(wl_ctrl)

        # Right: Blacklist
        bl_card = CardWidget(self)
        bl_lay = QVBoxLayout(bl_card)
        bl_lay.setContentsMargins(16, 14, 16, 14)
        bl_lay.setSpacing(10)
        bl_lay.addWidget(
            StrongBodyLabel("🚫 严格屏蔽黑名单（群聊 / 服务号 / 指定联系人）", bl_card)
        )

        self.listBl = ListWidget(bl_card)
        bl_lay.addWidget(self.listBl, 1)

        bl_ctrl = QHBoxLayout()
        bl_ctrl.setSpacing(6)
        self.entAddBl = LineEdit(bl_card)
        self.entAddBl.setPlaceholderText("输入屏蔽名称或前缀，回车添加...")
        self.entAddBl.setClearButtonEnabled(True)
        self.btnAddBl = PushButton(FluentIcon.ADD, "添加", bl_card)
        self.btnDelBl = PushButton(FluentIcon.DELETE, "删除", bl_card)
        bl_ctrl.addWidget(self.entAddBl, 1)
        bl_ctrl.addWidget(self.btnAddBl)
        bl_ctrl.addWidget(self.btnDelBl)
        bl_lay.addLayout(bl_ctrl)

        cols.addWidget(wl_card, 1)
        cols.addWidget(bl_card, 1)
        root.addLayout(cols, 1)


class KnowledgeBasePage(QWidget):
    """Local lightweight RAG knowledge base management and retrieval test page."""

    def __init__(self, pdf_supported: bool = True, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("knowledgeBasePage")

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 16, 24, 20)
        root.setSpacing(12)

        fmt_txt = (
            "支持格式: .txt / .md / .docx / .csv / .pdf"
            if pdf_supported
            else "支持格式: .txt / .md / .docx / .csv（安装 pypdf 后支持 .pdf）"
        )
        header = QVBoxLayout()
        header.setSpacing(2)
        header.addWidget(SubtitleLabel("个人知识库 (Lightweight RAG)", self))
        header.addWidget(
            CaptionLabel(
                f"≤3000字自动全量挂载，大文档本地 BM25 智能召回，上传后自动热生效  |  {fmt_txt}",
                self,
            )
        )
        root.addLayout(header)

        # Status & Switch card
        top_card = CardWidget(self)
        top_lay = QHBoxLayout(top_card)
        top_lay.setContentsMargins(16, 12, 16, 12)

        self.swKbEnabled = SwitchButton(top_card)
        self.swKbEnabled.setOffText("个人知识库已停用")
        self.swKbEnabled.setOnText("启用个人知识库辅助回复")
        self.lblKbStats = StrongBodyLabel("状态: 加载中...", top_card)

        top_lay.addWidget(self.swKbEnabled)
        top_lay.addStretch(1)
        top_lay.addWidget(self.lblKbStats)
        root.addWidget(top_card)

        # Toolbar card
        bar_card = CardWidget(self)
        bar_lay = QHBoxLayout(bar_card)
        bar_lay.setContentsMargins(14, 10, 14, 10)
        bar_lay.setSpacing(6)

        self.btnKbUpload = PrimaryPushButton(FluentIcon.ADD, "上传文件", bar_card)
        self.btnKbNewNote = PushButton(FluentIcon.EDIT, "新建笔记", bar_card)
        self.btnKbToggle = PushButton(FluentIcon.SYNC, "启用/停用", bar_card)
        self.btnKbPreview = PushButton(FluentIcon.VIEW, "预览内容", bar_card)
        self.btnKbDelete = PushButton(FluentIcon.DELETE, "删除选中", bar_card)
        self.btnKbOpenDir = PushButton(FluentIcon.FOLDER, "打开目录", bar_card)

        bar_lay.addWidget(self.btnKbUpload)
        bar_lay.addWidget(self.btnKbNewNote)
        bar_lay.addWidget(self.btnKbToggle)
        bar_lay.addWidget(self.btnKbPreview)
        bar_lay.addWidget(self.btnKbDelete)
        bar_lay.addStretch(1)
        bar_lay.addWidget(self.btnKbOpenDir)
        root.addWidget(bar_card)

        # Document Table card
        tbl_card = CardWidget(self)
        tbl_lay = QVBoxLayout(tbl_card)
        tbl_lay.setContentsMargins(12, 12, 12, 12)

        self.tblKb = TableWidget(tbl_card)
        self.tblKb.setColumnCount(6)
        self.tblKb.setHorizontalHeaderLabels(
            ["状态", "文档名称", "格式", "字数", "切片数", "导入时间"]
        )
        self.tblKb.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tblKb.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tblKb.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tblKb.verticalHeader().setVisible(False)
        hdr = self.tblKb.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        tbl_lay.addWidget(self.tblKb)
        root.addWidget(tbl_card, 1)

        # Bottom test & params card
        bot_card = CardWidget(self)
        bot_lay = QVBoxLayout(bot_card)
        bot_lay.setContentsMargins(14, 12, 14, 12)
        bot_lay.setSpacing(8)

        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(6)
        ctrl_row.addWidget(BodyLabel("🔍 检索测试:", bot_card))
        self.entKbQuery = LineEdit(bot_card)
        self.entKbQuery.setPlaceholderText("输入测试问题，验证知识库能否命中...")
        self.entKbQuery.setClearButtonEnabled(True)
        self.btnKbSearch = PrimaryPushButton(FluentIcon.SEARCH, "测试命中", bot_card)

        ctrl_row.addWidget(self.entKbQuery, 1)
        ctrl_row.addWidget(self.btnKbSearch)
        ctrl_row.addSpacing(8)
        ctrl_row.addWidget(BodyLabel("Top-K:", bot_card))
        self.spinKbTopK = SpinBox(bot_card)
        self.spinKbTopK.setRange(1, 8)
        ctrl_row.addWidget(self.spinKbTopK)

        ctrl_row.addWidget(BodyLabel("上限(字):", bot_card))
        self.spinKbMaxChars = SpinBox(bot_card)
        self.spinKbMaxChars.setRange(500, 6000)
        self.spinKbMaxChars.setSingleStep(200)
        ctrl_row.addWidget(self.spinKbMaxChars)

        self.btnKbSaveParams = PushButton(FluentIcon.SAVE, "保存", bot_card)
        ctrl_row.addWidget(self.btnKbSaveParams)
        bot_lay.addLayout(ctrl_row)

        self.txtKbTestOut = PlainTextEdit(bot_card)
        self.txtKbTestOut.setReadOnly(True)
        self.txtKbTestOut.setFixedHeight(86)
        self.txtKbTestOut.setPlainText(
            "💡 提示：双击上方文档可快速切换「启用/停用」；也可在【AI 仿真测试沙盒】直接测试结合知识库后的真实回复效果。"
        )
        bot_lay.addWidget(self.txtKbTestOut)
        root.addWidget(bot_card)


class SandboxPage(ScrollArea):
    """Interactive simulation sandbox for testing AI + Knowledge Base + Vision replies."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("sandboxPage")
        self.setWidgetResizable(True)

        container = QWidget(self)
        self.setWidget(container)
        self.enableTransparentBackground()

        root = QVBoxLayout(container)
        root.setContentsMargins(24, 16, 24, 24)
        root.setSpacing(14)

        header = QVBoxLayout()
        header.setSpacing(2)
        header.addWidget(SubtitleLabel("AI 仿真测试沙盒", container))
        header.addWidget(
            CaptionLabel(
                "模拟微信好友发送文字或图片，真实调用当前引擎、Prompt 与个人知识库验证回复效果",
                container,
            )
        )
        root.addLayout(header)

        # Input card
        in_card = CardWidget(container)
        in_lay = QVBoxLayout(in_card)
        in_lay.setContentsMargins(18, 16, 18, 16)
        in_lay.setSpacing(12)

        row_msg = QHBoxLayout()
        row_msg.setSpacing(8)
        row_msg.addWidget(BodyLabel("好友昵称:", in_card))
        self.entTestSender = LineEdit(in_card)
        self.entTestSender.setText("测试好友")
        self.entTestSender.setFixedWidth(150)
        self.entTestSender.setClearButtonEnabled(True)

        row_msg.addWidget(self.entTestSender)
        row_msg.addWidget(BodyLabel("发送内容:", in_card))
        self.entTestMsg = LineEdit(in_card)
        self.entTestMsg.setText("在干嘛呢？晚上一起吃个饭不？")
        self.entTestMsg.setClearButtonEnabled(True)
        row_msg.addWidget(self.entTestMsg, 1)

        self.ringLoading = IndeterminateProgressRing(in_card)
        self.ringLoading.setFixedSize(22, 22)
        self.ringLoading.setStrokeWidth(3)
        self.ringLoading.hide()

        self.btnRunTest = PrimaryPushButton(
            FluentIcon.PLAY, "触发 AI 拟真回复测试", in_card
        )
        row_msg.addWidget(self.ringLoading)
        row_msg.addWidget(self.btnRunTest)
        in_lay.addLayout(row_msg)

        row_img = QHBoxLayout()
        row_img.setSpacing(8)
        self.btnPickImg = PushButton(FluentIcon.PHOTO, "附带测试图片 (可选)", in_card)
        self.btnClearImg = PushButton(FluentIcon.CANCEL, "清除图片", in_card)
        self.lblTestImg = CaptionLabel(
            "未附带图片（选择本地图片可测试视觉模型看图回复）", in_card
        )
        row_img.addWidget(self.btnPickImg)
        row_img.addWidget(self.btnClearImg)
        row_img.addWidget(self.lblTestImg, 1)
        in_lay.addLayout(row_img)

        self.lblImgThumb = QLabel(in_card)
        self.lblImgThumb.hide()
        self.lblImgThumb.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.lblImgThumb.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        in_lay.addWidget(self.lblImgThumb)

        root.addWidget(in_card)

        # Output card
        out_card = CardWidget(container)
        out_lay = QVBoxLayout(out_card)
        out_lay.setContentsMargins(18, 16, 18, 16)
        out_lay.setSpacing(8)
        out_lay.addWidget(StrongBodyLabel("AI 回复输出（与微信聊天效果一致）", out_card))

        self.txtTestOut = PlainTextEdit(out_card)
        self.txtTestOut.setReadOnly(True)
        self.txtTestOut.setMinimumHeight(260)
        self.txtTestOut.setPlaceholderText("点击上方「触发 AI 拟真回复测试」后，在此查看真实生成结果...")
        out_lay.addWidget(self.txtTestOut, 1)
        root.addWidget(out_card, 1)
