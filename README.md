# Novel Context Compressor (小说上下文压缩器)

这是一个 AI 辅助的创作/分析工具，旨在帮助作者把长篇小说的章节压缩成结构化数据，以便追踪剧情节奏、人物动机与世界状态。

## 主要特性

- **章节深度解析**：自动提取每章摘要、情感基调及主要角色的心理/客观动机。
- **节奏度量 (Pacing Metrics)**：通过“剧情/命运”（Red）与“情感/关系”（Blue）双维度，为每章打分并提供文字证据。
- **全局状态跟踪 (World State)**：自动归档章节触发的秘密、伏笔与解答，持续更新世界状态。
- **灵活导入**：支持读取单个文本文件或一个目录下的章节文件（附带卷标）。
- **多格式导出**：支持章节提纲、节奏表格等，产出 CSV/JSON 等数据格式。

## 安装

确保已安装 Python 3.10 或以上版本。

```bash
# 在项目根目录安装
pip install -e .
```

## 配置

在项目根目录创建 `.env` 文件，可参考 `.env.example`，填入 OpenAI API Key 与 MongoDB 连接信息。

```env
OPENAI_API_KEY=your_api_key_here
OPENAI_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4-1106-preview
MONGO_URI=mongodb://localhost:27017/
MONGO_DB_NAME=novel_compressor
```

## 使用指南

### 1. 初始化项目

在工作目录下初始化一个新的小说项目：

```bash
novel-compress init MyNovel
```

这会创建 `input/` 与 `output/` 目录及若干配置文件。

### 2. 处理章节

将小说文本（如 `chapter1.txt`、`chapter2.txt`）放入 `input/` 目录，然后运行：

```bash
# 处理单个文件
novel-compress process input/chapter1.txt --volume 1

# 处理整个目录
novel-compress process input/ --volume 1

# 下一卷沿用上一卷的世界状态
novel-compress process input/volume2.txt --volume 2 --inherit-from 1
```

工具会读取文本，由 AI 生成结构化分析，并写入本地 MongoDB。
若卷内章节重新从 1 开始编号，可通过 `--inherit-from` 指定上一卷编号，使世界状态在第一章继续延续。

### 3. 结果导出

完成分析后，可导出多种视图：

```bash
# 导出“一句话提纲”
novel-compress export chapter-outline --volume 1 -o output/outline_v1.txt

# 导出节奏度量表 (CSV)
novel-compress export pacing-chart --volume 1 --format csv -o output/pacing_v1.csv
```

### 4. 剧情节奏曲线

在节奏 CSV 的基础上，一键生成美观直观的 Plotly 曲线图：

```bash
novel-compress report pacing --volume 1
```

默认读取 `output/pacing_v1.csv`，自动输出 `output/pacing_curve.html`（交互图）与 `output/pacing_curve.png`（静态图）。若 CSV 含 `Emotional Tone` 列，将按“上升/平稳/释放”对章节背景做柔和着色，更直观看到情绪趋势。
若需要自定义源数据或输出路径，可传入参数：

```bash
novel-compress report pacing --csv-path output/pacing_v2.csv --output-html output/custom_curve.html
```

> 提示：若要导出 PNG，需要提前 `pip install kaleido`；否则命令会提示安装建议，仍会生成 HTML 交互版。

### 5. 查询状态

查询指定章节的世界状态（例如有哪些角色掌握了关键情报）：

```bash
novel-compress query state --volume 1 --chapter 10
```

如果需要直接复制到协作文档，可以输出为 Markdown：

```bash
novel-compress query state --volume 1 --chapter 54 --format markdown > output/state_ch54.md
```

### 6. 运行测试

验证管线是否正常：

```bash
# 运行所有测试
novel-compress test

# 仅运行单元测试
novel-compress test --unit

# 冒烟/端到端测试（需正确配置 .env）
novel-compress test --smoke
```

## 目录说明

- 源码位于 `src/novel_compress/`
- Prompt 模板位于 `src/novel_compress/prompts/`
- 自动化测试位于 `tests/`

## 数据库

项目使用 MongoDB 存储分析数据：

- 连接配置：`.env` 中的 `MONGO_URI` 与 `MONGO_DB_NAME`
- 连接与单例：`src/novel_compress/db.py`
- 数据模型（Pydantic）：`src/novel_compress/models.py`
- 仓储与索引：
  - 章节：`src/novel_compress/repo/chapter.py`（集合名 `chapters`）
  - 世界状态：`src/novel_compress/repo/state.py`（集合名 `world_states`）
- 集合 JSON Schema 与初始化：`src/novel_compress/db_schema.py`

初始化/更新数据库（创建集合验证器与索引，幂等）：

```bash
novel-compress db init
```

导出集合的 JSON Schema（便于联调/文档）：

```bash
novel-compress db export-schema --out-dir output/schemas
```
