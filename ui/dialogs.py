"""Original pure PySide6 modal dialogs for Knowledge Base and Friend Personas."""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QWidget

from ui.widgets import (
    BodyLabel,
    CaptionLabel,
    ComboBox,
    LineEdit,
    ModernDialog,
    PlainTextEdit,
    SubtitleLabel,
    ToastManager,
)


class NewNoteDialog(ModernDialog):
    """Modal dialog for creating a new plain-text knowledge note."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(title="新建纯文本知识笔记", parent=parent)
        self.titleLabel = SubtitleLabel("新建纯文本知识笔记", self)
        self.lblTitle = BodyLabel("笔记标题:", self)
        self.entTitle = LineEdit(self)
        self.entTitle.setText("个人常用资料与问答")
        self.entTitle.setClearButtonEnabled(True)

        self.lblBody = CaptionLabel(
            "知识内容（可直接粘贴个人日程、商品报价、常见问题 FAQ 等）:",
            self,
        )
        self.txtBody = PlainTextEdit(self)
        self.txtBody.setPlaceholderText("在此输入或粘贴知识库内容...")
        self.txtBody.setMinimumSize(480, 240)

        self.viewLayout.addWidget(self.titleLabel)
        self.viewLayout.addWidget(self.lblTitle)
        self.viewLayout.addWidget(self.entTitle)
        self.viewLayout.addWidget(self.lblBody)
        self.viewLayout.addWidget(self.txtBody)

        self.yesButton.setText("保存并入库")
        self.cancelButton.setText("取消")
        self.setMinimumWidth(560)

    def validate(self) -> bool:
        """Ensure note content is not empty before accepting."""
        if not self.txtBody.toPlainText().strip():
            ToastManager.show(
                self,
                level="warning",
                title="内容为空",
                content="请输入笔记内容后再保存入库。",
                duration=2500,
                position="top",
            )
            return False
        return True

    def get_note_data(self) -> tuple[str, str]:
        """Return (title, body) entered by the user."""
        return self.entTitle.text().strip(), self.txtBody.toPlainText().strip()


class ChunkPreviewDialog(ModernDialog):
    """Modal dialog for previewing parsed chunks of a knowledge document."""

    def __init__(self, doc: dict, parent: QWidget | None = None):
        name = doc.get("name", "未知文档")
        super().__init__(title=f"文档切片预览 - {name}", parent=parent)
        enabled_txt = "启用" if doc.get("enabled", True) else "停用"
        chunks = doc.get("chunks", [])
        info = (
            f"文档：{name}  |  状态：{enabled_txt}  |  "
            f"总字数：{doc.get('char_count', 0)}  |  切片数：{len(chunks)}"
        )

        self.titleLabel = SubtitleLabel(f"文档切片预览 - {name}", self)
        self.infoLabel = CaptionLabel(info, self)
        self.infoLabel.setWordWrap(True)

        self.txtPreview = PlainTextEdit(self)
        self.txtPreview.setReadOnly(True)
        self.txtPreview.setMinimumSize(560, 340)

        blocks = []
        for ch in chunks:
            idx = ch.get("idx", 0) + 1
            c_len = ch.get("char_count", 0)
            c_txt = ch.get("text", "")
            blocks.append(f"--- [切片 #{idx} | {c_len} 字] ---\n{c_txt}")
        self.txtPreview.setPlainText("\n\n".join(blocks) if blocks else "（无切片内容）")

        self.viewLayout.addWidget(self.titleLabel)
        self.viewLayout.addWidget(self.infoLabel)
        self.viewLayout.addWidget(self.txtPreview)

        self.yesButton.setText("关闭")
        self.cancelButton.hide()
        self.setMinimumWidth(640)


class PersonaEditDialog(ModernDialog):
    """Modal dialog for adding or editing a per-friend persona."""

    def __init__(
        self,
        friend_name: str = "",
        persona_desc: str = "",
        edit_mode: bool = False,
        whitelist_candidates: list[str] | None = None,
        persona_templates: dict[str, str] | None = None,
        parent: QWidget | None = None,
    ):
        title_txt = "编辑好友专属人设" if edit_mode else "新增好友专属人设"
        super().__init__(title=title_txt, parent=parent)
        self._persona_templates = dict(persona_templates or {})
        self.titleLabel = SubtitleLabel(title_txt, self)

        self.lblFriend = BodyLabel(
            "好友微信备注名（或填“默认”作为未单独配置好友的兜底）:", self
        )
        self.entFriend = LineEdit(self)
        self.entFriend.setText(friend_name)
        self.entFriend.setPlaceholderText("例如：张三、老板、或填“默认”")
        self.entFriend.setClearButtonEnabled(True)
        if edit_mode and friend_name:
            self.entFriend.setReadOnly(True)

        self.cboQuickFriend = None
        if not edit_mode:
            candidates = []
            for name in (whitelist_candidates or []):
                s = str(name or "").strip()
                if s and s not in candidates:
                    candidates.append(s)
            if "默认" not in candidates:
                candidates.append("默认")
            if candidates:
                self.cboQuickFriend = ComboBox(self)
                self.cboQuickFriend.addItem("（从白名单 / 默认快选）")
                self.cboQuickFriend.addItems(candidates)
                self.cboQuickFriend.setMinimumWidth(220)
                self.cboQuickFriend.currentIndexChanged.connect(
                    self._on_quick_friend_picked
                )

        self.lblDesc = BodyLabel(
            "专属语气与互动人设描述（命中时优先覆盖上方全局风格）:", self
        )

        self.cboQuickTpl = None
        if self._persona_templates:
            self.cboQuickTpl = ComboBox(self)
            self.cboQuickTpl.addItem("一键套用优化人设模板（可选）...")
            self.cboQuickTpl.addItems(list(self._persona_templates.keys()))
            self.cboQuickTpl.currentIndexChanged.connect(self._on_template_picked)

        self.txtDesc = PlainTextEdit(self)
        self.txtDesc.setPlainText(persona_desc)
        self.txtDesc.setPlaceholderText(
            "例如：铁哥们互损：嘴硬心软爱拆台，1~2句短话顺着话茬反将一军，不用敬语不客套，不真骂脏话伤感情。"
        )
        self.txtDesc.setMinimumSize(480, 150)

        self.viewLayout.addWidget(self.titleLabel)
        self.viewLayout.addWidget(self.lblFriend)
        if self.cboQuickFriend is not None:
            friend_row = QHBoxLayout()
            friend_row.setSpacing(8)
            friend_row.addWidget(self.entFriend, 1)
            friend_row.addWidget(self.cboQuickFriend)
            self.viewLayout.addLayout(friend_row)
        else:
            self.viewLayout.addWidget(self.entFriend)

        self.viewLayout.addWidget(self.lblDesc)
        if self.cboQuickTpl is not None:
            self.viewLayout.addWidget(self.cboQuickTpl)
        self.viewLayout.addWidget(self.txtDesc)

        self.yesButton.setText("保存人设")
        self.cancelButton.setText("取消")
        self.setMinimumWidth(580)

    def _on_quick_friend_picked(self, idx: int) -> None:
        if idx <= 0 or self.cboQuickFriend is None:
            return
        self.entFriend.setText(self.cboQuickFriend.currentText().strip())
        self.cboQuickFriend.blockSignals(True)
        self.cboQuickFriend.setCurrentIndex(0)
        self.cboQuickFriend.blockSignals(False)

    def _on_template_picked(self, idx: int) -> None:
        if idx <= 0 or self.cboQuickTpl is None:
            return
        key = self.cboQuickTpl.currentText()
        tpl = self._persona_templates.get(key, "")
        if tpl:
            self.txtDesc.setPlainText(tpl)
        self.cboQuickTpl.blockSignals(True)
        self.cboQuickTpl.setCurrentIndex(0)
        self.cboQuickTpl.blockSignals(False)

    def validate(self) -> bool:
        """Ensure friend name and persona description are non-empty."""
        if not self.entFriend.text().strip():
            ToastManager.show(
                self,
                level="warning",
                title="缺少好友名称",
                content="请填写好友微信备注名（需与微信列表完全一致）。",
                duration=2500,
                position="top",
            )
            return False
        if not self.txtDesc.toPlainText().strip():
            ToastManager.show(
                self,
                level="warning",
                title="缺少人设描述",
                content="请输入该好友的专属人设描述。",
                duration=2500,
                position="top",
            )
            return False
        return True

    def get_persona_data(self) -> tuple[str, str]:
        """Return (friend_name, persona_description)."""
        return self.entFriend.text().strip(), self.txtDesc.toPlainText().strip()
