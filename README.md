<div align="center">

# 🤖 WeChat-AI-AutoReply
### 微信 AI 自动回复 (Zero-Mouse & Off-Screen Edition)

**基于视觉感知与 Win32 无痕挂载的 PC 微信 AI 自动回复**  
*100% 物理鼠标 0 移动 · 虚拟离屏隐形挂载 · 毫秒级自适应视觉感知 · 白名单硬核物理防火墙*

<p align="center">
  <img src="https://img.shields.io/badge/Version-v2.0.4-brightgreen?style=flat-square" alt="Version">
  <img src="https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D6?logo=windows&style=flat-square" alt="Platform">
  <img src="https://img.shields.io/badge/WeChat-3.x%20%7C%204.x%20Qt-07C160?logo=wechat&style=flat-square" alt="WeChat">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&style=flat-square" alt="Python">
  <a href="./LICENSE">
    <img src="https://img.shields.io/badge/License-AGPLv3-blue.svg?style=flat-square" alt="License">
  </a>
</p>

<p align="center">
  <a href="#-核心技术与产品亮点">核心亮点</a> ·
  <a href="#-视觉感知与防串发架构">系统架构</a> ·
  <a href="#-架构机制对比">架构对比</a> ·
  <a href="#-极简上手指南-quick-start">快速开始</a> ·
  <a href="#-仓库结构">目录结构</a> ·
  <a href="#-回归测试与开发协作">回归测试</a> ·
  <a href="#-开源许可证-license">开源协议</a>
</p>

</div>

---

## 🌟 核心技术与产品亮点

- **🖱️ 100% 物理鼠标 0 移动**  
  摒弃传统自动化工具（PyAutoGUI、按键精灵）抢夺光标的落后方式，点击切换好友与聚焦输入框采用底层 Win32 `PostMessageW` 无痕投递，**物理鼠标 100% 0 移动**；发送瞬间执行毫秒级瞬态焦点切入、剪贴板快照保护与注入，发送完毕自动复原用户原窗口焦点与剪贴板，日常办公近乎无感。

- **👻 虚拟离屏隐形挂载（Off-Screen Mode）**  
  微信窗口可一键收纳进 Windows 虚拟离屏区域（坐标负向离屏），实现**离屏 0 弹窗、视觉 0 遮挡**，DWM / PrintWindow 依然能高保真后台抓图；检测到微信最小化至任务栏（`IsIconic`）时引擎会自动安全暂停监听（绝不强行弹窗打断用户），还原或切回离屏后自动恢复。

- **👁️ 全分辨率自适应视觉双轨感知**  
  - **多维分割线自由拉伸校准**：纯 NumPy IQR 抗离群投影 + 两级低对比度适配（`< 3ms`），自动锁定 `sidebar_w`、`chat_start_x`、`titlebar_h`（区分微信 4.0 顶部控制条与聊天顶栏双横线）、`header_h` 与 `input_h`；全面兼容深/浅色主题、100%–250%+ DPI、左栏自由拉伸至窗口 `75%` 宽度及 `3440×1440` 带鱼屏极窄左栏。
  - **顶栏防 `⊕` 越界 + 绿条兜底**：顶栏 OCR 严格锁定在 `chat_start_x` 右侧并过滤纯图标符号，彻底杜绝将左栏搜索框旁的 `⊕` 按钮误识为好友名称；左栏绿底激活项按行绿占比锁定昵称行并自动避开同行时间戳。
  - **局部 ROI 精准裁剪 + 三轨像素哈希缓存**：拆分 Header / Sidebar / Chat 三轨独立哈希与原分辨率 OCR，单侧变动仅重跑对应 1 轨，静态非白名单红点 0 次多余 OCR；发送前两阶段懒裁剪核验仅跑顶栏 ROI。

- **🛡️ 白名单物理级硬核防火墙**  
  - 严格仅对**白名单内的指定好友**触发回复，`is_header=True` 严格校验防止复合名或短名越配；
  - 物理级阻断任何微信群聊、服务号、订阅号、陌生人私聊，配备发送前二次校验、沉降期窗口变化熔断与真彩绿底差分验收。

- **🎨 现代双色卡片控制中心（纯 PySide6 原创 UI）**  
  基于纯 **PySide6（LGPLv3）** 与原创 QSS/QPainter 组件库的现代化桌面控制台，模块化拆分为控制台与实时监控、AI 引擎、人设词、白名单防火墙、个人知识库与仿真测试沙盒 6 大页面；支持浅色/深色主题一键切换（联动 Win11 原生标题栏深浅色）、平滑动效与非阻塞 Toast 轻提示。

- **🎭 千人千面人设 · 本地个人知识库 · 多模态识图与语音**  
  内置 16 套全局人设与好友专属备注四级容错解析；支持 `.txt` / `.md` / `.docx` / `.csv` / `.pdf` 上传即热生效的直通 + BM25 双模式检索；支持好友图片原画裁剪视觉理解与语音气泡原生「转文字」感知；原生兼容 MiMo、DeepSeek、MiniMax、Qwen、Kimi、GLM 等 OpenAI 协议模型。

---

## 🔄 视觉感知与防串发架构

```mermaid
flowchart LR
    A["DWM / PrintWindow 离屏抓图"] --> B["多维分割线自适应校准 (IQR + DPI)"]
    B --> C["三轨像素哈希哨兵 (Header / Sidebar / Chat)"]
    C -->|无变动且无红点| D["毫秒级跳过 (0 OCR)"]
    C -->|局部变动| E["原分辨率分轨 ROI 裁剪 OCR"]
    E --> F{"双轨门禁 & 防火墙"}
    F -->|群聊 / 黑名单 / 非白名单| G["物理拦截熔断"]
    F -->|通道A: 当前会话命中| H["真彩气泡聚合 + 语音转文字/识图"]
    F -->|通道B: 当前已回完且有白名单红点| R["文字锚定红点静默切窗"]
    R -.-> A
    H --> S["0.35s 像素沉降 + 顶栏防切窗复核"]
    S --> I["千人千面人设 + 知识库/多模态推理"]
    I --> J["发前两阶段顶栏纠偏 + 瞬态切焦秒回并复原"]
    J --> K["底部/全右栏三态绿底差分闭环验收"]
```

---

## 📊 架构机制对比

| 对比维度 | 传统 Hook / 内存注入 | 传统按键精灵 / 坐标点击 | 🤖 本项目 (视觉离屏+消息调度) |
| :--- | :--- | :--- | :--- |
| **安全性** | ❌ 易被特征风控/封号 | ⚠️ 易点击漂移 | ✅ **100% 外部视觉感知无内存注入，规避协议篡改风控** |
| **鼠标干扰** | ✅ 不影响鼠标 | ❌ **严重抢夺光标，无法正常工作** | ✅ **物理鼠标 0 移动，离屏 0 弹窗，发信瞬态切焦后自动复原** |
| **窗口状态** | 必须在前台或特定状态 | ❌ 窗口必须顶层置顶 | ✅ **离屏隐身挂载 / 后台被遮挡可用（最小化自动暂停不强弹）** |
| **防串发机制** | 依赖内存协议解析 | ❌ 极易错位串发 | ✅ **OCR + 句柄 + 白名单三重物理熔断** |
| **版本与拉伸适配** | 每次微信更新必须重写基址 | 依赖固定分辨率与固定窗宽 | ✅ **深浅主题 / 3.x & 4.x / 任意 DPI 与自由拖拽** |

---

## 🚀 极简上手指南 (Quick Start)

### 从源码运行 (Run from Source)

> [!IMPORTANT]
> 请勿将个人真实 `api_key` 或真实联系人名单提交至公共仓库；日常调试仅修改本地复制生成的 `wechat_config_dev.json`（已被 `.gitignore` 严格排除）。

> [!TIP]
> - **环境要求**：推荐 **Windows 10 / 11 + Python 3.10–3.12**（避免 3.13+ 上 `onnxruntime` 轮子兼容问题）。
> - **运行前提**：首次运行会自动加载本地 RapidOCR 模型；运行时需保持 PC 微信已登录且处于**可见或离屏状态**（切勿最小化到任务栏，否则引擎会自动暂停监听）。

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
复制配置模板文件（Windows PowerShell 或 CMD）：
```powershell
# PowerShell
Copy-Item wechat_config.example.json wechat_config_dev.json

# CMD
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

<details>
<summary>展开查看核心配置示例（完整字段见 wechat_config.example.json）</summary>

```json
{
    "ai_engine": "openai_api",
    "openai_api": {
        "api_key": "",
        "api_base": "https://api.xiaomimimo.com/v1",
        "model": "mimo-v2.6-flash",
        "temperature": 0.7
    },
    "whitelist_mode": true,
    "whitelist": [
        "好友备注A",
        "好友备注B"
    ],
    "blacklist": [
        "微信团队",
        "文件传输助手",
        "腾讯新闻",
        "微信支付",
        "服务通知",
        "订阅号消息"
    ],
    "reply_delay_seconds": 0.0,
    "check_interval_seconds": 0.8,
    "friend_personas": {
        "好兄弟A": "铁哥们互损：嘴硬心软爱拆台，1~2句短话顺着话茬反将一军，随口带点熟人称呼，不用敬语不客套，不真骂脏话伤感情。",
        "熟人老友B": "知心老友日常：松弛自然、偶尔调侃接梗，像平时拿手机随手打字一样聊家常，有来有回不端架子。",
        "默认": "真人好友模式：语气随和、口语化、真诚得体（未命中专属好友时兜底启用）"
    },
    "knowledge_base": {
        "enabled": true,
        "direct_threshold": 3000,
        "top_k": 3,
        "max_context_chars": 1800
    },
    "enable_image_vision": true,
    "enable_voice_to_text": false,
    "prompt_preset": "🌟 真人日常 · 随和自然 (默认)"
}
```

</details>

---

## 📁 仓库结构

```text
WeChat-AI-AutoReply/
├── wechat_ai_bot_dev.py          # 后台常驻感知与调度核心 (自适应分割线校准+OCR+Win32路由)
├── wechat_bot_gui_dev.py         # 现代化控制中心 GUI (纯 PySide6 卡片 UI + 知识库 + 沙盒)
├── ui/                           # 自研纯 PySide6 主题、图标、组件、页面与弹窗模块
├── knowledge_base.py             # 轻量级本地个人知识库引擎 (多格式解析 + 直通/BM25 检索)
├── media_vision.py               # 多模态视觉裁图与微信语音安全「转文字」感知模块
├── kill_wechat_bot_dev.py        # 安全进程清理终结脚本 (精准定向关闭守护)
├── wechat_config.example.json    # 工业级通用脱敏配置文件模板
├── requirements.txt              # Python 依赖清单
├── 回归测试_*.py                 # 分割线校准 / 防串发匹配 / 多模态 / 知识库自动化回归套件
├── .gitignore                    # 工业级排除规则 (严防私密配置、知识库与日志外泄)
├── LICENSE                       # GNU AGPL-3.0 开源许可证
└── README.md                     # 项目说明文档
```

---

## 🧪 回归测试与开发协作

在仓库根目录可直接运行 4 套自动化回归测试套件，校验视觉分割线校准、防串发匹配、多模态识图/语音及知识库检索引擎：

```powershell
python 回归测试_ROI与分割线校准.py
python 回归测试_防串发匹配.py
python 回归测试_多模态识图与语音.py
python 回归测试_知识库引擎.py
```

欢迎通过 GitHub Issues 反馈使用问题或提交 Pull Request 共同完善；提交 PR 前请先确认上述 4 套回归测试全部通过，且变更中绝不包含 `wechat_config_dev.json`、个人密钥或运行日志。

---

## ⚠️ 免责声明 (Disclaimer)

1. 本项目仅供技术交流与计算机视觉/自动化技术学习研究使用；
2. 本项目不涉及任何反编译、DLL 注入或针对微信协议的破解篡改，全流程遵循 Windows 标准窗口消息与辅助感知交互规范；
3. 请合理配置并使用自动化助手，使用者须自行承担使用过程中的相关法律与合规责任。

---

## 📄 开源许可证 (License)

本项目基于 [GNU Affero General Public License v3.0 (AGPL-3.0)](./LICENSE) 许可协议开源。
