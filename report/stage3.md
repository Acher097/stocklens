# 股语 StockLens · 第三阶段

[打开交互式行情看板](https://stocklens-gmrg.onrender.com/) · [换股示例](https://stocklens-gmrg.onrender.com/?code=300750) · [资讯采集](https://stocklens-gmrg.onrender.com/news.html) · [API 文档](https://stocklens-gmrg.onrender.com/docs)

StockLens 用 FastAPI 获取 A 股真实历史日线，在后端按时间顺序计算量价指标，再由浏览器中的 Apache ECharts 6.1.0 渲染联动图表。图表库、许可证和 NOTICE 随项目提供。无需申请行情令牌或安装前端依赖。

## 演示

1. 打开首页查看贵州茅台。输入六位 A 股代码并回车，或在右侧自选股中切换。搜索也支持列表内的常用公司名。星标保存在当前浏览器。
2. 日 K 与成交量共用日期轴。悬停、拖动、滚轮或底部滑块可查看历史区间，右侧显示所选区间的涨跌幅、价格上下界、日均成交量和异常放量次数。
3. 默认显示 MA 与 BOLL。点击 MACD 打开第二个副图，点击放量开关显示或隐藏黄色菱形。查看指标说明可了解口径。展开图表后按 Esc 还原。
4. 导出 CSV 只包含当前可见区间的日线及所有后端指标。切到资讯采集页会带入股票代码，点击抓取可请求东方财富新闻标题和搜索摘要。

## 本地启动

建议使用 Python 3.11。解压后在本文件所在目录运行以下命令。

```bash
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

访问 [本地看板](http://127.0.0.1:8000/)。Windows 安装依赖后也可双击“启动项目.bat”。需启动 HTTP 服务，直接打开 HTML 无法访问 API。

## 数据口径与计算

- `GET /api/market/600519` 返回标的、上游来源、抓取时间、状态和最近至多 550 个交易日的日线。代码也支持带交易所的格式，如 `000001.SZ`。使用 `?summary=true` 只返回末 20 行，`?refresh=true` 请求重新采集。健康检查路径为 `/api/health`。
- `backend/market.py` 通过 HTTPX 请求[新浪财经日线](https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData?symbol=sh600519&scale=240&ma=no&datalen=550)，失败后尝试[腾讯证券日线](https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh600519,day,,,550,)。校验 OHLC 范围、去重、日期升序。价格为元，不复权。新浪成交量为股，腾讯主板、创业板和北交所返回的手数乘 100，科创板按股读取。初始成交量的精度可能因来源而异。
- MA5、MA10 为简单移动均线。BOLL(20,2) 采用 20 日收盘均值和总体标准差。窗口不足时留空。MACD 的 DIF 为 EMA12 − EMA26，DEA 为 DIF 的 EMA9，柱高采用 2 × (DIF − DEA)，初始 EMA 取首日收盘价，初始 DEA 为 0。异常放量表示当日成交量至少为此前五个交易日均量的两倍。
- 先用完整返回序列计算指标，再截取区间。区间收益以首个可见交易日的前收为基准，缺失时用首日开盘价。除权除息可能导致价格跳变。盘中最后一根日 K 可能尚未收盘，行情可能延迟。仅供课程演示。
- 常规内存缓存 5 分钟，手动刷新最短间隔 10 秒。状态 fresh 表示本次上游获取成功，cached 表示命中缓存。两源失败时标为 stale 或 snapshot，使用同代码上次成功结果或 data/daily 中 8 只股票的历史日线。快照显示交易日期。没有该股真实数据时报告错误。可运行 `python -m scripts.daily_samples` 更新本地快照。
- 二阶段采集接口和 SQLite 样本继续保留，Render 免费实例的新增记录可能在重启或部署后消失。历史材料放在 report 目录。

## 测试与部署

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

接口测试使用随附真实历史数据和独立测试样例。浏览器回归需要 Chrome、Node 和 Playwright。可用 `npm install --no-save --package-lock=false playwright` 准备运行库。另开终端在 8033 端口启动服务，运行 `node tests/browser.cjs`。可用 BASE_URL 指定其他地址。浏览器回归会联网查询样本之外的股票。

部署使用仓库中的 Dockerfile 或 render.yaml。构建命令为 `pip install -r requirements.txt`，启动命令为 `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`。首次访问可能需要等待实例启动。

## 方法参考

[Apache ECharts 官方 K 线与成交量联动示例](https://github.com/apache/echarts-examples/blob/gh-pages/public/examples/ts/candlestick-brush.ts) · [布林带参数说明](https://www.fidelity.com/learning-center/trading-investing/technical-analysis/technical-indicator-guide/bollinger-bands) · [MACD 计算说明](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/macd-moving-average-convergence-divergence-oscillator) · [AKShare 数据源和单位变更记录](https://github.com/akfamily/akshare/blob/main/docs/changelog.md)
