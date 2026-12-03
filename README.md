# 股语 StockLens

自然语言处理课程大作业 · 第一阶段。以金融文本研究台为界面，跑通 **输入股票代码 → 后端查询 → 行情与资讯展示** 的前后端完整链路。

**在线体验：https://stocklens-gmrg.onrender.com**

代码仓库：https://github.com/Acher097/stocklens

已部署至 Render Free（$0/月实例），闲置后可能休眠，首次唤醒会有延迟。本次使用公开仓库连接，后续提交可在 Render 控制台手动部署。

> 当前所有价格均为固定随机种子生成的 Mock 数据，资讯是人工编写的教学样本。没有接入真实行情、真实新闻、情感模型或价格预测。无需 API Key。

## 本地启动

需要 Python 3.10 或更新版本（推荐 3.11）。在本目录执行：

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

打开 http://127.0.0.1:8000 。API 文档为 http://127.0.0.1:8000/docs 。已安装依赖的 Windows 用户也可双击 `启动项目.bat`。

本项目有后端服务，**不能通过双击 HTML 运行**。前端无 npm 依赖与构建步骤，不会加载外部字体或 CDN。

## 体验路径

1. 默认查询贵州茅台 `600519`；输入 `000001` 查询平安银行，验证价格、图表和资讯一起更新。
2. 可选择宁德时代 `300750`、招商银行 `600036`、比亚迪 `002594`。
3. 切换 7 / 30 / 90 个样本日，悬停图表查看日期与价格，导出当前样本 CSV。
4. 筛选经营、行业、风险、研究资讯，点击资讯阅读全文。
5. 输入 `abc`、`999999` 或 `600519.SZ`，观察参数格式或不支持股票的错误反馈。

查询失败会保留上次成功的数据并明确提示。连续查询采用 AbortController 和请求序号保护，较慢的旧响应不会覆盖最新查询。

## 架构

```text
frontend/                 浏览器原生 ES 模块、响应式 CSS、SVG 图表
    app.js                fetch 请求、状态更新、筛选与导出
    config.js             可配置独立后端地址
backend/
    main.py               FastAPI 路由、参数校验、CORS、静态资源服务
    data.py               数据适配层：可复现 Mock 行情与新闻
tests/                    API 测试与浏览器端到端检查
report/                   一页学术格式报告（LaTeX 源码和 PDF）
render.yaml               Render Blueprint 部署配置
Dockerfile                容器部署配置
```

前后端按目录与职责分离，通过 HTTP/JSON API 通信。默认同源托管以减少部署成本，也可以分别启动：前端 `python -m http.server 5173 --directory frontend`，后端保持 8000，并将 `frontend/config.js` 的 `STOCKLENS_API_BASE` 改为 `http://127.0.0.1:8000`。生产环境应通过 `ALLOWED_ORIGINS` 配置实际前端来源，多个来源以英文逗号分隔。

| 接口 | 用途 |
|---|---|
| `GET /api/health` | 服务健康与数据模式 |
| `GET /api/stocks` | 可用股票列表 |
| `GET /api/stocks/{code}?period=30` | 查询快照、历史和资讯，支持 7 / 30 / 90 |

代码支持六位数字及 `.SH` / `.SZ` 后缀，后缀与市场不符返回 404。错误格式或不支持的周期返回 422，未收录的股票返回 404。JSON 顶层包含 `stock`、`quote`、`history`、`news`、`meta`。

## 数据说明

固定样本日期为 2026-12-02。每只股票使用自己的随机种子生成 90 个样本日，最后一个收盘价归一到该股票的演示基准价。同一代码重复查询结果一致，较短周期是完整序列的后缀。样本日仅排除周末，未模拟法定休市日。

“最高/最低”均指所选区间的收盘价极值，不是日内最高/最低。新闻文本与事件均为教学样本。后续替换 `data.py` 数据适配层即可接入真实数据，再增加实体、事件与情绪分析；当前页面明确标注这些 NLP 能力尚未实现。

## 检查

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

15 项 API 检查覆盖五只股票、三种周期、错误输入、市场校验、跨域与数据一致性。浏览器脚本需另外安装 Playwright，并保持服务运行：

```bash
npm install --no-save playwright
npx playwright install chromium
node tests/browser.cjs
```

已有 Playwright 可以通过 `PLAYWRIGHT_PATH` 指定安装位置；使用本机 Edge 可通过 `EDGE_PATH` 指定浏览器路径。`BASE_URL` 可设为部署后的地址，以复用相同检查。截图和临时文件写入 `artifacts/`，不进入仓库。

## 部署

目标代码仓库：https://github.com/Acher097/stocklens

### Render

把项目上传到仓库根目录后，在 Render 中新建 Blueprint，选择该仓库并读取 `render.yaml`。配置使用 Python 3.11、健康检查 `/api/health`，启动命令监听 Render 提供的 `PORT`。免费方案是否可用以平台当时规则为准，首次访问可能需要等待唤醒。

部署成功后以平台实际返回的 HTTPS 地址为准，依次检查主页、`/api/health`、`/docs`，并查询 `600519` 与 `000001`。尚未获得部署地址时，不应把 localhost 或预想域名当成线上链接提交。

### 自有服务器 / Docker

```bash
docker build -t stocklens .
docker run -d --name stocklens -p 8000:8000 stocklens
```

可通过服务器域名的反向代理与 HTTPS 对外开放服务。不要把 GitHub 密码或 Token 提交到仓库。

## Vibe Coding

先确定查询闭环与数据契约，再生成后端、界面和部署配置。将原生模块与 FastAPI 分离，减少首阶段依赖和部署变量。对 AI 生成代码的重点校验包括：不同代码是否真的返回不同数据、非法输入是否正确响应、旧请求是否覆盖新请求、Mock 是否被误称为真实金融信息。
