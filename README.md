# 股语 StockLens · 第二阶段

独立保存的第二阶段版本，第一阶段项目与提交材料保留原样。本阶段接入真实 A 股场外财经资讯，实现输入代码或关键词 → 网络抓取 → 清洗去重 → SQLite 存储 → 原始/清洗对照展示。

## 运行

需要 Python 3.10+，推荐 3.11。在本目录执行：

```bash
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8002
```

浏览器访问 http://127.0.0.1:8002 ，接口文档 http://127.0.0.1:8002/docs 。已安装依赖后可双击 `启动二阶段.bat`。不能直接双击 HTML 运行。

随包带有真实采集的 SQLite 数据库，启动后即可查看已采集记录；这属于历史数据展示，页面会明确提示。输入 `600519`、`300750` 或 `储能` 后点击“抓取真实资讯”可以重新联网抓取。每页最多 20 条，最多 3 页，数据源实际返回可能较少或为空。

## 数据来源与采集范围

- 真实来源：东方财富公开财经搜索 `https://search-api-web.eastmoney.com/search/jsonp`。
- 采集对象：新闻标题、搜索摘要、来源媒体、发布时间、来源链接及源记录 ID。**摘要不是全文**，没有付费搜索 API 或伪造占位数据。
- 已知十个股票代码自动映射公司名称；其他六位代码直接作为源关键词查询，匹配结果以源站为准。关键词直接检索。
- 来源接口无稳定性承诺，结构变化、访问限制或断网会明确报错，不会退回 Mock；已存批次不受影响。每页间隔 0.5 秒，失败最多重试 3 次，不高并发抓取。

## 清洗、去重与存储

`backend/collector.py` 使用 HTMLParser 清除标签和 script/style 内容，解码 HTML 实体，执行 NFKC 规范化、控制字符清理与空白合并。原始字段始终保留；前端以 textContent 显示原文，避免把源 HTML 当作网页执行。

`backend/storage.py` 使用 SQLite：

| 表 | 内容 |
|---|---|
| batches | 输入、实际检索词、抓取时间、计数、完整接口响应 |
| documents | 去重后的原始/清洗字段、URL、时间、来源、SHA-256 |
| observations | 每批每条原始记录、对应文档、inserted/duplicate/invalid 状态 |

URL 统一为 HTTPS 并移除查询参数和锚点；标准 URL 相同或规范化摘要 SHA-256 相同即视为重复。该规则能识别相同摘要的转载，属于精确去重，不是语义去重；不同文章可能因相同摘要而合并。全部原始观测仍可导出，不会丢弃证据。重复批次可以引用既有文档，所以“新增入库”不一定等于“有效结果”。失败的多页采集不写入不完整批次。

数据库默认 `data/stocklens.sqlite3`，可使用 `STOCKLENS_DB` 改路径。免费云主机若没有持久磁盘，重启可能丢失新增记录，因此本作业按本地 SQLite 交付；第一阶段线上站点没有被本阶段覆盖。

## 接口

- `POST /api/collect`：`{"query":"600519","pages":2}`，同步采集并持久化。
- `GET /api/documents?batch_id=1`：读取指定批次；省略则返回最近一次。
- `GET /api/batches`：最近 20 个采集批次。
- `GET /api/export/1`：导出该批次完整响应、所有原始观测、清洗后去重文档。
- `GET /api/health`：服务状态。

前端支持按来源发布时间排序、关键词精确包含优先排序；后者只是词面匹配，不是模型相关性分数。日期以源接口发布时间为准，抓取时间以 UTC 保存、页面转为北京时间展示。

## 已完成的真实抓取

2026-12-08 北京时间实际抓取，详情见 `data/exports/`：

| 批次 | 输入 | 原始 | 新增 | 重复 | 无效 | 批次去重文档 |
|---|---|---:|---:|---:|---:|---:|
| 1 | 600519 → 贵州茅台 | 40 | 36 | 4 | 0 | 36 |
| 2 | 600519 → 贵州茅台 | 40 | 8 | 32 | 0 | 38 |
| 3 | 储能 | 40 | 36 | 4 | 0 | 36 |

两次茅台采集时间不同，来源结果有更新，因此第二次新增 8 条；32 条命中已有文档。不同批次的结果并非固定不变的假数据。

## 检查

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
# 可选：再次采集并导出真实样本
python -m scripts.collect_sample 600519
```

12 项自动检查通过，覆盖清洗、参数、JSONP 解析、URL 规范化、去重与原始数据留存、跨批次持久化、接口及源站错误保护。单元测试用小型合成 fixture 验证处理逻辑，**不将 fixture 作为真实样本**；真实验证样本独立存于数据库和 exports。

浏览器已核验历史批次切换、排序、文档选择、原始 JSON、导出下载以及 390px 布局，无页面脚本报错。真实联网采集由 CLI 使用同一套 collector/storage 逻辑完成，前端展示来自相同 SQLite。


## GitHub 与现有 Render 更新

此目录应作为仓库根目录的第二阶段新版，保留 GitHub 历史提交即可回溯第一阶段；本地第一阶段目录不动。新增部署文件包括 render.yaml、Dockerfile 和第二阶段测试工作流。

现有 Render 服务保持 Python 3.11、构建 pip install -r requirements.txt、启动 uvicorn backend.main:app --host 0.0.0.0 --port $PORT。代码上传后，在现有服务选择 Manual Deploy → Deploy latest commit。不要新建收费实例。

Render 自动环境标识会触发页面临时存储提示；也可设置 STOCKLENS_STORAGE_MODE=ephemeral 明确声明。免费文件系统会在重启/重新部署后丢失新增 SQLite 内容，代码包内真实历史数据可恢复，采集后应导出 JSON。长期持久化需要另行连接持久数据库或挂载持久磁盘，当前没有声称永久保存云端数据。

部署后检查 /api/health：version=2.0.0、mode=real-news、storage_persistent=false。首页应为第二阶段采集台，然后实际抓取 600519 验证上游访问。若云端被来源限制，应显示真实错误，不切换 Mock。上线状态须以实际部署验证为准。
