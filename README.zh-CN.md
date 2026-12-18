# Traffic Insights

[English](README.md) | 简体中文

用 Python 根据 [Traffic Watch](https://github.com/MARKYangL/traffic-watch) 每小时发布的测量数据，生成每周的高速公路车流报告。

在线页面：https://markyangl.github.io/traffic-insights/

## 每周报告包含什么

每个摄像头每周一份报告（周一到周日，太平洋时间）：

- **覆盖情况。** 有记录的整点时段和测到的时段数，以及其余时段为什么没测到（视频流离线、摄像头被转动、正在标定、分析失败）。还列出每种识别方式和标定方式各产生了多少个时段。
- **典型车速和车流量。** 各时段车速中位数的中位数，以及每小时车辆数的中位数。
- **工作日和周末对比。** 如果某一侧大部分时段是自动标定的（摄像头可能转到了别的角度），会加一条提示。
- **按小时统计。** 车速和车流量图表，以及车流最多和车速最慢的时段。
- **与上周相比。** 车速和车流量相对上一份报告的变化；如果两周之间测量方法变了，就不做比较。
- **超速占比。** 超过该摄像头超速阈值的车辆比例。
- **最慢的时段。** 车速中位数最低的 3 个时段。

**数据不足会直接说明，不会硬给数字。** 一个数字至少要有 3 个时段支撑才会显示，否则页面写「数据不足（n 个时段）」。一周测到的时段少于 20 个时，页面顶部会标明。

每份报告发布两种格式：JSON（`reports/<摄像头>/<周>.json`，汇总在 `reports/index.json`）和中英文网页。

## 运行方式

- GitHub Actions 每周一 10:23 UTC 运行，这时太平洋时间的周日已经结束。它读取 Traffic Watch 公开的数据，生成最近三个完整周的报告（这样晚到的记录也能进入对应那一周），提交到 `data` 分支（这个分支的历史就是存档），再把网站部署到 GitHub Pages。
- 只有当某一周的原始记录变了，才会重新生成那一周的报告：每份报告都保存了输入记录的 SHA-256。
- 任何一次下载失败，这次运行就什么都不写。
- 哪些时段算数的规则和 Traffic Watch 完全一致：状态为 `ok` 的时段算测到；标记为 `few-vehicles` 或 `implausible` 的时段不参与车速统计；每小时车辆数按跟踪到的车辆估算。

费用：零。用的是公开仓库的 GitHub Actions 和 GitHub Pages。

## 本地运行

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest                      # 测试
ruff check . && mypy        # 代码检查和类型检查
python -m traffic_insights build --data out --backfill     # 用在线数据生成所有完整周的报告
python -m traffic_insights site --data out --out _site     # 生成网页
```

`build` 也可以用 `--last`（上一个完整周和它之前的两周）或 `--week 2026-W50`，加上 `--source-dir` 可以读取本地的一份公开文件副本（测试用的是 `tests/fixtures/site`）。

## 目录结构

| 路径 | 内容 |
| --- | --- |
| `src/traffic_insights/model.py` | Traffic Watch 的记录，以及哪些时段算数的规则 |
| `src/traffic_insights/weeks.py` | 太平洋时间的 ISO 周 |
| `src/traffic_insights/fetch.py` | 读取 Traffic Watch 数据和 Lens 摄像头列表 |
| `src/traffic_insights/stats.py` | 每周报告的统计（pandas） |
| `src/traffic_insights/store.py` | 报告的存储和索引 |
| `src/traffic_insights/charts.py` | 按小时的图表（matplotlib，SVG） |
| `src/traffic_insights/site.py`、`templates/`、`static/` | 中英文网页（Jinja2），每页都有描述、规范地址和分享预览；`static/og.png` 是预览用的图片 |
| `src/traffic_insights/cli.py` | `build` 和 `site` 命令 |
| `tests/` | pytest 测试；`tests/fixtures/site` 是一小份公开文件的副本 |
| `.github/workflows/` | `ci`（代码检查、类型检查、测试）和 `weekly`（生成并部署） |

## 数据

测量数据来自 Caltrans 的公开摄像头，由 [Lens](https://github.com/MARKYangL/lens) 分析，Traffic Watch 发布。只使用数字：不使用视频和图片，不识别车牌。

## 许可证

MIT
