# 小红书舆情分析平台

一个支持 Web 操作的小红书评论采集与舆情分析平台。系统提供链接采集、CSV 导入、任务跟踪、规则情感分析、评论检索、数据导出和 PDF 报告生成能力。

> 本项目仅供学习和研究使用。使用时请遵守平台服务条款、数据保护要求和当地法律法规。

## 功能特性

- **Web 管理界面**：工作台、任务中心、任务详情、分析看板、评论数据和报告中心。
- **链接采集任务**：输入小红书笔记链接，通过本机 Chrome 和 Selenium 采集评论。
- **CSV 数据导入**：上传已有评论 CSV，无需重新采集即可完成分析。
- **后台任务执行**：API 与采集 Worker 分离，长任务不会阻塞页面请求。
- **中断自动恢复**：Worker 重启后可恢复采集、分析或报告阶段中断的任务。
- **舆情分析**：基础统计、正负中性规则分析、关键词、热门评论、活跃用户和时间分布。
- **数据管理**：任务历史、评论分页、关键词搜索、情感筛选和点赞排序。
- **文件导出**：下载安全处理后的 CSV 和 PDF 舆情报告。
- **本地持久化**：使用 SQLite 保存任务、评论、分析结果、文件和任务事件。

## 技术栈

### 前端

- Vue 3 + TypeScript + Vite
- Vue Router + Pinia
- Element Plus + ECharts
- Axios + Tailwind CSS

### 后端

- FastAPI + Pydantic + Uvicorn
- SQLAlchemy + SQLite
- Pandas + jieba + ReportLab
- Selenium + webdriver-manager

## 环境要求

- Python 3.10 或更高版本
- Node.js 18 或更高版本
- Chrome 浏览器
- Windows 为当前主要验证环境

## 安装

### 1. 安装后端依赖

在项目根目录执行：

```powershell
python -m pip install -r requirements.txt
```

### 2. 安装前端依赖

```powershell
cd frontend
npm install
```

ChromeDriver 由程序自动管理，默认缓存在项目本地 `.wdm` 目录。系统仅接受小红书官方 HTTPS 笔记链接，不会访问用户提交的任意域名。

## 启动 Web 平台

完整运行需要同时启动 **API、Worker、前端** 三个进程。建议分别使用三个终端。

### 1. 启动 API

在项目根目录执行：

```powershell
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

接口地址：

- API：<http://127.0.0.1:8000>
- OpenAPI 文档：<http://127.0.0.1:8000/docs>

### 2. 启动任务 Worker

在项目根目录打开另一个终端：

```powershell
python -m api.worker
```

Worker 负责执行链接采集、规则分析和 PDF 报告生成。**如果没有启动 Worker，链接任务会一直显示“等待中”。**

默认使用可见 Chrome，方便用户确认访问页面和完成人工登录。程序不会注入隐藏自动化特征的脚本，也不会主动绕过平台安全机制。

Worker 使用项目专用的 `storage/browser-profile/` 保存本地 Chrome 登录会话。首次使用需要扫码，之后会在小红书会话仍有效时自动复用，不需要每个任务重复登录。该目录可能包含登录 Cookie，应仅保存在本机，不要上传、共享或提交到版本控制。

### 3. 启动前端

```powershell
cd frontend
npm run dev
```

默认访问地址：<http://127.0.0.1:5173>

如果 5173 端口已被占用，Vite 会自动使用 5174 等其他端口，请以终端显示的地址为准。

## 使用说明

### 链接采集

1. 打开前端的“任务中心”。
2. 输入完整的小红书笔记链接和目标评论数量。
3. 提交任务后保持 Worker 运行。
4. Chrome 打开后，在浏览器中完成小红书登录。
5. 等待任务依次经过等待登录、采集、规则分析、报告生成和完成阶段。
6. 进入分析页查看结果，或在评论页和报告中心下载文件。

任务状态包括：

| 状态 | 含义 |
|---|---|
| `pending` | 等待 Worker 领取 |
| `waiting_login` | Worker 已领取，等待浏览器登录 |
| `scraping` | 正在采集评论 |
| `analyzing` | 正在执行规则分析 |
| `reporting` | 正在生成 PDF 报告 |
| `completed` | 任务完成 |
| `failed` | 任务失败，可查看错误并重试 |
| `cancelled` | 任务已取消 |

### CSV 导入

CSV 文件必须使用 UTF-8 或 UTF-8 BOM 编码，大小不超过 10 MB，并包含以下字段：

```text
用户名,评论内容,发布时间,点赞数
```

可选字段：

```text
序号,爬取时间
```

示例：

```csv
序号,用户名,评论内容,发布时间,点赞数,爬取时间
1,用户A,很好用推荐,1小时前,1.2万,2026-07-22 10:00:00
2,用户B,体验不太好,昨天,25,2026-07-22 10:00:00
```

点赞数支持普通数字以及 `万`、`千`、`w`、`k` 等单位。

## 采集安全策略

- 仅允许 `https://xiaohongshu.com` 和 `https://www.xiaohongshu.com` 的标准笔记地址。
- 页面发生跳转时会再次校验域名、协议、端口和认证信息，阻止访问非官方地址。
- 单个采集任务最多请求 1000 条评论、滚动 100 次，最长运行 15 分钟。
- 创建采集任务具有频率限制，同时运行的采集任务数量也受到限制。
- 仅在评论容器内点击明确的评论展开按钮，不执行全页面模糊点击。
- 页面源码默认不保存；仅显式配置调试文件时才会写入本地。
- CSV 导出会中和公式前缀，降低使用 Excel 打开文件时的公式注入风险。
- Worker 返回受控错误信息，不向页面暴露本机路径和底层异常细节。
- 任务结束后始终关闭浏览器资源；Worker 重启后自动恢复中断任务。

建议使用专门的测试账号，按最小必要范围采集数据，避免高频、批量或未经授权的数据收集。

## PDF 报告内容

新版 PDF 报告采用统一的数据洞察视觉设计，包含：

1. 深色封面、数据规模与报告生成时间。
2. 情绪态势、讨论焦点、传播时效和互动表现四项关键结论。
3. 评论总数、参与用户、累计点赞和平均评论字数指标卡。
4. 正面、负面、中性评论的饼图、数量和占比。
5. 评论时间分布横向图表。
6. TOP 15 热门关键词及相对热度。
7. TOP 10 热门评论内容、点赞数和发布时间。
8. TOP 10 活跃用户排行。
9. 根据负面占比动态生成的舆情研判建议。
10. 统一页眉、页脚和页码。

用户名、评论、关键词和发布时间等外部文本在进入 PDF 前均会进行安全转义；字段缺失或数值异常时会显示降级内容，而不是中断报告生成。

## API 概览

| 方法 | 路径 | 功能 |
|---|---|---|
| `POST` | `/api/v1/tasks/scrape` | 创建链接采集任务 |
| `POST` | `/api/v1/tasks/import` | 上传 CSV 并分析 |
| `GET` | `/api/v1/tasks` | 查询任务列表 |
| `GET` | `/api/v1/tasks/{id}` | 查询任务详情和事件 |
| `POST` | `/api/v1/tasks/{id}/cancel` | 取消任务 |
| `POST` | `/api/v1/tasks/{id}/retry` | 重试失败或取消的任务 |
| `GET` | `/api/v1/tasks/{id}/analysis` | 获取分析结果 |
| `GET` | `/api/v1/tasks/{id}/comments` | 分页查询评论 |
| `GET` | `/api/v1/tasks/{id}/export.csv` | 下载评论 CSV |
| `POST` | `/api/v1/tasks/{id}/report` | 重新生成 PDF 报告 |
| `GET` | `/api/v1/tasks/{id}/report.pdf` | 下载 PDF 报告 |
| `GET` | `/api/v1/browser/status` | 检查 Chrome 环境 |

完整参数和响应结构请查看 OpenAPI 文档。

## 项目结构

```text
.
├── api/
│   ├── main.py                 # FastAPI 应用与路由
│   ├── worker.py               # 数据库任务 Worker
│   ├── service.py              # 任务、分析、导出与报告服务
│   ├── models.py               # SQLAlchemy 数据模型
│   ├── database.py             # SQLite 与会话配置
│   ├── data/app.db             # 本地数据库，运行后生成
│   └── tests/test_api.py       # 后端自动化测试
├── frontend/
│   ├── src/pages/              # 工作台、任务、分析、评论和报告页面
│   ├── src/components/         # 公共界面组件
│   ├── src/api/                # 前端 API 客户端
│   ├── src/stores/             # Pinia 状态管理
│   └── package.json            # 前端依赖与脚本
├── storage/tasks/              # 按任务隔离的 CSV 与 PDF 文件
├── xhs_scraper.py              # Selenium 评论采集引擎
├── sentiment_analyzer.py       # 规则舆情分析引擎
├── report_generator.py         # PDF 报告生成器
├── run_all.py                  # 旧版命令行完整流程
├── generate_report.py          # 旧版命令行报告入口
├── requirements.txt            # Python 依赖
└── README.md
```

## 传统命令行方式

Web 平台之外，原有命令行入口仍可使用。

### 完整流程

```powershell
python run_all.py
```

### 单独生成报告

```powershell
python generate_report.py comments.csv
```

## 数据和文件

- SQLite 数据库：`api/data/app.db`
- 任务文件目录：`storage/tasks/{task_id}/`
- 采集源文件：`source.csv`
- PDF 报告：`report.pdf`
- ChromeDriver 缓存：`.wdm/`
- 专用浏览器会话：`storage/browser-profile/`

运行数据、数据库、报告和浏览器驱动缓存不应提交到版本控制。

## 测试与构建

### 后端测试

```powershell
python -m unittest discover -s api/tests -v
```

测试覆盖 CSV 导入、任务查询、规则分析、评论筛选、安全导出、报告生成、字体回退、Worker 执行和中断恢复。

### 前端检查

```powershell
cd frontend
npm run check
npm run lint
npm run build
```

## 常见问题

### 链接任务一直显示“等待中”

确认独立 Worker 正在运行：

```powershell
python -m api.worker
```

API 只创建任务，不会直接执行 Selenium 采集。

### 任务停留在规则分析阶段

Worker 异常关闭可能中断正在处理的任务。重新启动 Worker 后，系统会自动恢复处于等待登录、采集、分析或报告阶段的中断任务。

### 没有打开 Chrome

- 检查本机是否已安装 Chrome。
- 访问 `/api/v1/browser/status` 查看检测结果。
- 检查 Worker 终端中的错误信息。
- 确保项目目录和 `.wdm` 目录具有写入权限。

### 为什么要求重新扫码登录

- 首次运行时必须在项目专用 Chrome 会话中完成一次登录。
- 后续任务会复用 `storage/browser-profile/` 中的登录状态。
- 如果小红书会话到期、账号主动退出、删除该目录或更换运行环境，需要重新扫码。
- 不要同时启动多个 Worker 使用同一个浏览器会话目录，否则 Chrome 可能提示配置目录被占用。

### 没有采集到评论

- 确认已经在自动打开的 Chrome 中完成登录。
- 确认笔记链接可以正常访问并存在公开评论。
- 页面结构变化时，现有 CSS 选择器可能需要更新。
- 避免频繁请求，以免触发平台风控。

### PDF 中文或特殊字符异常

系统优先使用本机中文字体，找不到时使用 ReportLab 的中文字体回退。用户名和评论内容会在进入 PDF 前进行转义，避免特殊字符破坏报告。

## 当前限制

- 当前定位为本地单用户应用，不包含注册登录和多租户隔离。
- 链接采集依赖可见 Chrome 和人工登录，不适合直接部署为纯云端无头服务。
- 情感分类是关键词规则分析，不代表高精度机器学习模型结果。
- 小红书页面结构变化可能导致采集选择器失效。
- 当前采集使用浏览器页面自动化，不提供绕过登录、验证码、访问控制或平台风控的能力。
- 请合理控制采集频率和数据保留范围。

## 更新日志

### v3.0.0（2026-07-22）

- 新增 Vue 3 Web 管理界面和分析看板。
- 新增 FastAPI、SQLite 和任务 API。
- 新增独立 Selenium Worker 和任务阶段追踪。
- 新增 CSV 导入、评论筛选、CSV/PDF 下载。
- 新增 Worker 中断任务自动恢复。
- 修复 ChromeDriver 用户目录锁文件权限问题。
- 修复空 CSV、点赞单位解析、PDF 字体回退和特殊字符转义问题。
- 强化小红书链接白名单、跳转校验、采集上限、任务节流和错误脱敏。
- 移除自动化特征隐藏逻辑，默认使用可见浏览器完成人工登录。
- 重构 PDF 报告，新增可视化封面、关键结论、情感图表、时间分布和研判建议。
- 新增后端自动化测试和前端类型检查、Lint、生产构建流程。

### v2.0.0（2026-03-13）

- 新增舆情分析、PDF 报告和一键命令行流程。

### v1.0.0（2026-03-12）

- 初始版本，支持基础评论采集和 CSV 导出。
