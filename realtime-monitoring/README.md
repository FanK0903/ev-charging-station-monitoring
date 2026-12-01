# 电车充电站实时监控平台：监控与事件处理

本目录与同一仓库的 `../data-integration/` 共同组成完整项目。总体功能、架构与第一阶段说明见 [根 README](../README.md)。

## 快速运行

依赖 Python 3.13 和 Docker Desktop。运行前启动 Docker Desktop：

```bash
./start.sh --short
```

首次运行创建 `.venv` 并安装 `requirements.txt` 中的依赖。如果系统 `python3` 不是 3.13，可先执行：

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./start.sh --short
```

打开 http://127.0.0.1:8765。脚本会生成完整模拟数据，再回放所有站点的初始价格和六个完整充电会话，共 614 条事件，发布过程至少约一分钟。回放结束后网页保持运行，按 Ctrl+C 停止应用。

## 其他入口

```bash
# JupyterLab，按顺序运行 code/run_project.ipynb
./start.sh notebook

# 回放在指定源时间窗口内开始的会话
./start.sh --replay-start 09:00 --replay-end 09:15

# 短回放完成后自动退出，用于联调
./start.sh --short --check

# 全量回放，至少约 3.8 小时
./start.sh

# Docker 方式：GitHub 整理版默认短演示
# outputs/database 中随仓库提供的种子数据库通过卷挂载供容器使用。
docker compose -f config/compose.yaml up --build
```

Notebook 的最后一个 `project.stop()` 单元会停止应用；查看界面时先不执行该单元。脚本停止后如需停止项目消息代理，执行 `docker compose -f config/compose.yaml down`。

## 回放时间与事件

源时间固定按 UTC+10 解释，`HH:MM` 对应默认生成日期 2026-09-01。跨日窗口使用 `2026-09-01T23:00`、`2026-09-02T01:00` 等完整时间。

选择范围为开始时间在 `[start, end)` 的会话，保留它们的完整读数和结束事件，包括窗口结束后的事件。窗口开始前已经活动的会话不被选中。价格事件包含各站点起始已知价格及所选会话生命周期内的价格变化。选择在发布端执行，事件时间和 ID 保持不变。

`--short` 与时间窗口参数不能同时使用。每条 MQTT 消息采用 QoS 1，相邻发送至少间隔 0.1 秒。事件包括 `price_update`、`session_start`、`meter` 和 `session_end`。

## 配置

| 环境变量 | 默认值／作用 |
| --- | --- |
| `MQTT_HOST` | `127.0.0.1` |
| `MQTT_PORT` | `1883` |
| `MQTT_TOPIC` | `COMP5339/Group06/charger/events` |
| `MQTT_USERNAME` / `MQTT_PASSWORD` | 可选，外部代理认证 |
| `DASHBOARD_HOST` | `127.0.0.1` |
| `DASHBOARD_PORT` | `8765` |

本地默认消息端口未监听时，程序尝试通过 Docker Compose 启动 broker。使用自定义 MQTT 主机或端口时，需要先自行启动对应代理。

地图使用在线瓦片、Leaflet 和 Chart.js；首次安装依赖、构建镜像需要网络。AEMO 输入缓存已包含在仓库中。

## 种子数据库与两阶段衔接

`inputs/cleaned_ev_chargers.csv` 与第一阶段的 `01_acquisition_cleaning_spatial/data/processed/person_a_ev_sa4.csv` 完全一致。

GitHub 版的 `outputs/database/comp5339_assignment2.duckdb` 是精简种子：保留第一阶段的 1,958 条充电站记录、225 条增强记录等数据，并建立空的第二阶段事件表。每次启动复制种子到新的运行目录，再接收本次事件。该文件不包含历史全量回放。

可以从同一仓库的第一阶段数据库重建种子：

```bash
.venv/bin/python code/build_seed_database.py --output outputs/database/rebuilt_seed.duckdb
```

脚本默认读取 `../data-integration/03_augmentation_matching_database/comp5339_assignment1.duckdb`，也支持 `--source`。为了避免覆盖，它要求目标路径不存在。核验新的第一阶段数据后，同时更新 `inputs/cleaned_ev_chargers.csv` 和正式种子文件；保留原种子备份，不替换正在运行的数据库。

## 数据与存储设计

- 输入为 427 个合格 DC 站点、1,622 个接口，城市／区域分别为 277／150 个站点。
- 默认生成日期 2026-09-01，种子 5339，城市和区域每接口每天基础需求参数均为 2.7，每分钟生成电表读数。
- 生成数据中的站点零售价格根据历史批发电价模拟；充电活动来自概率仿真。
- 每次运行写入 `outputs/runs/<timestamp>/`：生成数据、`charging.duckdb`、`publisher.jsonl`、`subscriber.jsonl` 及 `summary.json`。
- 接收回执与类型化业务表分开，使用主外键关联第一阶段站点、事件、会话和读数。
- 原始数据和处理结果均保留，支持重复事件识别、乱序协调和结果追溯。
- 当前价格、活动会话、站点用量以及历史曲线从业务表查询，网页每约 1.5 秒更新。

## 目录

| 路径 | 内容 |
| --- | --- |
| `code/` | 生成器、数据准备、发布、订阅、数据库、网页、Notebook 和种子构建 |
| `inputs/` | 清洗后的充电站、合格站点与 AEMO 缓存 |
| `config/` | SQL 模式、迁移、Mosquitto、Docker 和 ER 图 |
| `outputs/database/` | 受版本控制的精简种子 |
| `outputs/runs/` | 本机新运行结果，Git 忽略 |
| `evidence/` | 原交付时的界面截图和验证摘要 |
| `docs/ORIGINAL_DELIVERY_NOTES.md` | 原交付包说明，作为历史记录保留 |

## 验证说明

原全量回放摘要记录 136,991 条接受事件、4,041 个已完成会话和 102,512.451 kWh 模拟电量。原完整数据库、CSV 和全量日志未放入 Git，按以上入口可重新生成。

本次仓库整理单独检查了合并后的输入、种子初始化与运行行为，结果见 [上传验证记录](../docs/PUBLICATION_VALIDATION.md)。历史说明中的完整数据库状态和输出路径描述对应原交付包，不应当作当前种子的内容。
