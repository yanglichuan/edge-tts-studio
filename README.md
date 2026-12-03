# Edge-TTS Studio

基于 Python (`aiohttp` + `edge-tts`) 与原生 HTML/CSS/JS 构建的本地多语种神经网络语音合成工作台。零前端构建依赖、开箱即用，支持全球 300+ 神经网络音色筛选、实时试听、参数微调、频谱可视化与可点击跳转的同步 SRT 字幕预览。

![Edge-TTS Studio 界面预览](docs/screenshots/studio-dark.png)

## 核心特性

- **全球音色库与收藏夹**：自动加载全部 Edge-TTS 神经网络音色（含中文、美式/英式英语、日语、韩语及 Multilingual 多语言音色），支持关键词搜索、语种标签筛选、性别筛选与本地收藏。
- **秒级音色试听**：每个音色卡片及文本工作区均支持快速试听，后端直接返回音频流，不产生冗余历史文件。
- **精细化参数配置**：
  - 语速（Rate）：`-50%` ~ `+100%`
  - 音调（Pitch）：`-50Hz` ~ `+50Hz`
  - 音量（Volume）：`-50%` ~ `+50%`
  - 字幕对齐粒度：支持句子级（`SentenceBoundary`）与词级（`WordBoundary`）
  - 内置「标准播报」「轻快讲解」「沉稳旁白」「慢速跟读」快捷预设
- **文本工作区**：支持导入本地 `.txt`/`.md`/`.srt` 文件、多语种示例模板一键填入、实时字数与预计时长估算，以及 `Cmd/Ctrl + Enter` 快捷键合成。
- **工作室播放器与同步字幕**：
  - Web Audio API 实时频谱波形可视化
  - 播放/暂停、进度拖动、`0.75x ~ 2.0x` 倍速回放与循环播放
  - 自动生成并解析 SRT 字幕，播放时实时高亮当前句，点击任意字幕可跳转至对应时间点
  - 一键下载 MP3 音频、下载 SRT 字幕或复制字幕文本
- **本地历史与深浅主题**：自动持久化最近 50 条合成记录，支持回放、载入参数到编辑器与删除；支持一键切换深色 / 浅色主题。

## 快速开始

### 1. 环境要求
- Python `3.10+`
- 网络可访问 Microsoft Edge TTS 服务

### 2. 安装依赖
```bash
git clone git@github.com:yanglichuan/edge-tts-studio.git
cd edge-tts-studio
pip3 install -r requirements.txt
```

### 3. 启动服务
```bash
python3 -m server.app --host 127.0.0.1 --port 8788
```

启动后在浏览器打开：<http://127.0.0.1:8788>

## 项目结构

```text
edge-tts-studio/
├── server/
│   ├── app.py            # aiohttp 应用入口与命令行参数解析
│   ├── config.py         # 端口、路径、校验边界与默认试听语料配置
│   ├── http_handlers.py  # REST API 与静态资源路由处理器
│   ├── models.py         # 请求参数校验模型与数据结构
│   └── tts_service.py    # 音色 TTL 缓存、流式语音/字幕合成与历史管理
├── static/
│   ├── index.html        # 工作台页面结构
│   ├── styles.css        # 深浅双主题样式与响应式布局
│   └── app.js            # 音色筛选、播放器、频谱可视化与字幕同步逻辑
├── tests/
│   ├── test_models.py    # 参数边界与安全校验单元测试
│   └── test_tts_service.py # 合成服务与缓存逻辑单元测试
├── docs/screenshots/     # 界面预览截图
├── requirements.txt
└── README.md
```

## HTTP API 一览

| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| `GET` | `/api/health` | 健康检查 |
| `GET` | `/api/voices?refresh=1` | 获取全部可用音色列表（支持 `refresh=1` 强制刷新缓存） |
| `POST` | `/api/preview` | 快速试听，直接返回 `audio/mpeg` 音频流 |
| `POST` | `/api/synthesize` | 生成完整 MP3 音频与 SRT 字幕并写入本地历史 |
| `GET` | `/api/history` | 获取历史合成记录列表 |
| `DELETE` | `/api/history/{record_id}` | 删除指定历史记录及关联文件 |
| `GET` | `/api/audio/{record_id}` | 播放或下载音频（加 `?download=1` 触发下载） |
| `GET` | `/api/subtitles/{record_id}` | 读取或下载 SRT 字幕（加 `?download=1` 触发下载） |

## 运行测试

```bash
python3 -m unittest discover -s tests -v
```
