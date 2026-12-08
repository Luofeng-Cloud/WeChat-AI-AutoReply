<div align="center">

# 🤖 WeChat-AI-AutoReply
### 微信 AI 自动回复 (Zero-Mouse & Off-Screen Edition)

**基于视觉感知与 Win32 无痕挂载的 PC 微信 AI 自动回复**  
*100% 物理鼠标 0 移动 · 虚拟离屏隐形挂载 · 毫秒级视觉双轨感知 · 白名单硬核物理防火墙*

<p align="center">
  <img src="https://img.shields.io/badge/Version-v2.0.1-brightgreen?style=flat-square" alt="Version">
  <img src="https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D6?logo=windows&style=flat-square" alt="Platform">
  <img src="https://img.shields.io/badge/WeChat-3.x%20%7C%204.x%20Qt-07C160?logo=wechat&style=flat-square" alt="WeChat">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&style=flat-square" alt="Python">
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/License-AGPLv3-blue.svg?style=flat-square" alt="License">
  </a>
</p>

</div>

---

## 🌟 核心技术与产品亮点

- **🖱️ 100% 物理鼠标 0 移动**  
  摒弃传统自动化工具（PyAutoGUI、按键精灵）抢夺光标的落后方式，采用纯底层的 Win32 消息句柄投递（PostMessage / SendMessage）。在后台极速切入、粘贴、发送消息，**您的鼠标指针完全不移动、键盘打字不被打断**！

- **👻 虚拟离屏隐形挂载（Off-Screen Mode）**  
  微信窗口可一键收纳进 Windows 虚拟离屏空间（坐标负向离屏区域），桌面 0 弹窗、无视觉干扰。即便微信被完全遮挡或离屏隐身，DWM / PrintWindow 依然能高保真捕捉画面并静默秒回。

- **👁️ 毫秒级双轨视觉感知**  
  - **视觉分割线自动校准**：纯 NumPy 连续边缘投影（2032×1378 仅 ~10ms）自动校准侧边栏、会话列表、顶栏与输入框边界，兼容浅/深色主题、手动拖拽分隔条、超宽最大化窗口与 200% 高 DPI 缩放，异常时平滑回退比例公式。
  - **局部 ROI 精准裁剪 OCR + 三轨像素哈希缓存**：将扫描拆分为 Header / Sidebar / Chat 三轨独立哈希缓存与原分辨率 ROI 裁切（自动回投整窗坐标），单侧变动仅重跑对应 1 轨，静态非白名单红点彻底做到 0 次多余 OCR；发送前采用两阶段懒裁剪核验（正常命中仅跑 `< 4%` 顶栏 ROI）。
  - **RapidOCR 本地高频引擎**：纯本地 ONNX Runtime 毫秒级文字切片识别，新消息极速捕获，支持连发聚合应答。

- **🛡️ 白名单物理级硬核防火墙**  
  - 严格仅对**白名单内的指定好友**触发回复；
  - 物理级阻断任何微信群聊、服务号、订阅号、陌生人私聊；
  - 配备发送前双重二次校验与重定向熔断机制，杜绝任何串发事故。

- **🎨 现代双色卡片控制中心（纯 PySide6 原创 UI）**  
  全面重构为基于纯 **PySide6（LGPLv3）** 与原创 QSS/QPainter 组件库的现代化桌面控制台，模块化拆分为控制台与实时监控、AI 引擎、人设词、白名单防火墙、个人知识库与仿真测试沙盒 6 大页面；支持浅色/深色主题一键切换（联动 Win11 原生标题栏深浅色）、平滑页面/导航/开关动效、非阻塞浮层 Toast 轻提示，彻底脱离 `PySide6-Fluent-Widgets` 第三方依赖，独立自主采用 **GNU AGPL-3.0** 协议开源。

- **🎭 千人千面个性化人设（Personas）**  
  内置 16 套全局人设预设与 16 套好友快捷人设模板，支持好友备注名「精确 → 去空格 → 忽略大小写 → 默认兜底」四级容错解析，并将命中好友的专属人设提升为最高优先级覆盖执行，无缝贴合主人本人日常口吻。

- **📚 本地个人知识库（Lightweight RAG）**  
  支持在控制中心一键上传 `.txt` / `.md` / `.docx` / `.csv` / `.pdf` 文档或直接新建文本笔记。内置**双模式自适应检索**（小文档自动全量直通，大文档本地毫秒级 BM25 智能召回），上传即热生效，零额外向量 API 费用且严格保留真人日常口吻。

- **🖼️ 多模态识图与语音自动转文字**  
  支持自动识别聊天流中好友发来的照片与表情包，免弹窗原画裁剪直传多模态视觉模型（如 `mimo-v2.6-flash` / `gpt-4o` / `qwen-vl`）；同时可选开启好友语音自动触发微信原生「转文字」（OCR 严格定位防误点）并无缝回复。

- **🌐 主流大模型无缝兼容**  
  原生支持 OpenAI 标准协议，可接入 **DeepSeek (V3/R1)**、**MiniMax**、**Qwen (通义千问)**、**Moonshot (Kimi)**、**智谱 GLM**、**ChatGPT (GPT-4o)** 等主流 API。

---

## 📊 架构机制对比

| 对比维度 | 传统 Hook / 内存注入 | 传统按键精灵 / 坐标点击 | 🤖 本项目 (视觉离屏+消息调度) |
| :--- | :--- | :--- | :--- |
| **安全性** | ❌ 易被特征风控/封号 | ⚠️ 易点击漂移 | ✅ **100% 外部感知无注入，零封号风险** |
| **鼠标干扰** | ✅ 不影响鼠标 | ❌ **严重抢夺光标，无法正常工作** | ✅ **100% 物理鼠标 0 移动，零干扰** |
| **窗口状态** | 必须在前台或特定状态 | ❌ 窗口必须顶层置顶 | ✅ **离屏挂载/后台静默/被覆盖均可秒回** |
| **防串发机制** | 依赖内存协议解析 | ❌ 极易错位串发 | ✅ **OCR + 句柄 + 白名单三重物理熔断** |
| **版本适应性** | 每次微信更新必须重写基址 | 依赖固定分辨率 | ✅ **完美通配微信 3.x / 4.x Qt 架构** |

---

## 🚀 极简上手指南 (Quick Start)

### 源码运行与开发部署 (Run from Source)

#### 1. 克隆仓库
```bash
git clone https://github.com/Luofeng-Cloud/WeChat-AI-AutoReply.git
cd WeChat-AI-AutoReply
```

#### 2. 安装依赖
```bash
pip install -r requirements.txt
```

#### 3. 配置文件准备
复制配置模板文件：
```bash
copy wechat_config.example.json wechat_config_dev.json
```
在 `wechat_config_dev.json` 中配置您的 `api_key`、`api_base` 以及好友白名单 `whitelist`。

#### 4. 运行可视化控制中心
```bash
python wechat_bot_gui_dev.py
```
或直接无界面静默守护运行核心：
```bash
python wechat_ai_bot_dev.py
```

---

## ⚙️ 核心配置说明 (`wechat_config.json`)

```json
{
    "ai_engine": "openai_api",
    "openai_api": {
        "api_key": "sk-your-key-here",
        "api_base": "https://api.xiaomimimo.com/v1",
        "model": "mimo-v2.6-flash",
        "temperature": 0.7
    },
    "whitelist_mode": true,
    "whitelist": [
        "好友微信备注名A",
        "好友微信备注名B"
    ],
    "friend_personas": {
        "好友微信备注名A": "死党互损模式：说话幽默接地气、互怼开玩笑，绝不客套拘谨",
        "默认": "真人好友模式：语气随和、口语化、真诚得体"
    },
    "check_interval_seconds": 0.8,
    "prompt_preset": "🌟 真人日常 · 随和自然 (默认)"
}
```

---

## 📁 仓库结构

```text
WeChat-AI-AutoReply/
├── wechat_ai_bot_dev.py          # 后台常驻感知与调度核心 (OCR+Win32消息路由+离屏抓图)
├── wechat_bot_gui_dev.py         # 现代化控制中心 GUI (纯 PySide6 原创现代卡片 UI + 实时日志 + 知识库 + 沙盒)
├── ui/                           # 自研纯 PySide6 主题、图标、组件、页面与弹窗 (theme.py / icons.py / widgets.py / pages.py / dialogs.py)
├── knowledge_base.py             # 轻量级本地个人知识库引擎 (多格式解析 + 直通/BM25 双模式检索)
├── media_vision.py               # 多模态视觉裁图与微信语音安全「转文字」感知模块
├── kill_wechat_bot_dev.py        # 安全进程清理终结脚本 (精准定向关闭守护)
├── wechat_config.example.json    # 工业级通用脱敏配置文件模板
├── .env.example                  # 环境变量配置模板
├── requirements.txt              # Python 依赖清单
├── .gitignore                    # 工业级排除规则 (严防私密配置、知识库与日志外泄)
├── LICENSE                       # GNU AGPL-3.0 开源许可证
└── README.md                     # 项目说明文档
```

---

## ⚠️ 免责声明 (Disclaimer)

1. 本项目仅供技术交流与计算机视觉/自动化技术学习研究使用；
2. 本项目不涉及任何反编译、DLL 注入或针对微信协议的破解篡改，全流程遵循 Windows 标准窗口消息与辅助感知交互规范；
3. 请合理配置并使用自动化助手，使用者须自行承担使用过程中的相关法律与合规责任。

---

## 📄 开源许可证 (License)

本项目基于 [GNU Affero General Public License v3.0 (AGPL-3.0)](LICENSE) 许可协议开源。