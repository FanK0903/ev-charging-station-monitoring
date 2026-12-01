# 电车充电站实时监控平台

**EV Charging Station Real-time Monitoring Platform**

一个贯通多源数据集成、地理匹配、充电事件模拟、消息传输、数据库存储和实时可视化的数据工程项目。

本仓库将 COMP5339 的两次小组作业合并为同一个项目、一次初始提交：`data-integration/` 负责建立可信的充电站基础数据，`realtime-monitoring/` 在此基础上生成和回放充电事件，并通过 MQTT、DuckDB 和网页仪表板呈现动态状态。保留原始代码署名、课程生成器引用及团队贡献说明。

> 充电站资料和 AEMO 历史批发电价来自实际数据源；充电活动、电表读数和各站零售价格为模拟数据。这里的“实时”指消息回放、接收和界面更新，不代表接入了真实充电桩的实时遥测。

## 功能总览

| 阶段 | 功能 | 主要输出 |
| --- | --- | --- |
| 数据获取 | TfNSW 充电站、ABS SA4 边界、Open Charge Map 外部站点 | 原始数据缓存、来源及校验记录 |
| 清洗与空间整合 | 字段标准化、缺失和异常检查、坐标与行政区域匹配 | 清洗后充电站表、空间文件、质量报告 |
| 外部数据融合 | 距离与文本相似度匹配、候选排序、歧义处理及审计 | 增强属性、匹配证据、DuckDB 数据库 |
| 充电仿真 | 车辆到达、充电过程、电表读数及价格生成 | 会话、分钟读数、价格 CSV 和事件流 |
| 消息与存储 | MQTT QoS 1 发布／订阅、去重、校验、待处理事件协调 | 原始回执、规范化事件和业务表 |
| 动态监控 | 站点地图、占用状态、充电曲线、价格和历史用量 | 约 1.5 秒刷新的网页仪表板 |

## 数据流程

```mermaid
flowchart TD
    A[TfNSW 充电站数据] --> C[清洗与标准化]
    B[ABS SA4 地理边界] --> C
    C --> D[空间整合后的充电站]
    O[Open Charge Map 等外部证据] --> M[候选匹配与质量核验]
    D --> M
    M --> DB[(第一阶段 DuckDB)]
    D --> S[筛选可模拟 DC 站点]
    P[AEMO 历史批发电价] --> G[模拟价格和充电过程]
    S --> G
    G --> E[按时间排序的 JSONL 事件]
    E --> PUB[MQTT 发布端]
    PUB --> Q[Mosquitto Broker]
    Q --> SUB[订阅端：校验、去重、存储]
    DB --> LIVE[(每次运行独立 DuckDB)]
    SUB --> LIVE
    LIVE --> WEB[地图、会话曲线与用量统计]
```

## 第一阶段：数据集成

### 数据获取、清洗与空间匹配

- 获取 TfNSW 充电站记录和 ABS SA4 边界，保存下载来源、时间及文件校验信息。包含联系人字段的原始目录响应只保存在本机。
- 标准化运营商、充电类型、功率、接口数量、地址和邮编等字段。
- 检查缺失值、坐标有效性、重复／共享坐标和字段不一致问题。
- 将站点坐标与 SA4 边界进行空间关联，保留无法可靠匹配的记录及原因。
- 输出清洗 CSV、GeoPackage、质量统计和未匹配记录。

### 外部站点信息增强

- 使用 Open Charge Map API 或本机缓存，整理站点和接口数据；公开仓库不附带含联系人与用户评论的原始 API 响应。
- 综合地理距离、地址／名称相似度、邮编及运营商证据生成候选匹配。
- 使用 1 km 候选范围，并对邮编冲突、低置信度和竞争候选执行规则核验。
- 自动接受条件包含地址相似度不低于 0.85，或 100 m 内同时具备运营商及邮编支持；有歧义的候选进入进一步核验。
- 保存接受匹配审计、拒绝原因、覆盖率和最终增强属性。
- 汇总输入还包含 Evie、Ampol、Exploren、BP 的外部证据；当前仓库提供这些证据快照，独立在线采集代码以实际包含文件为限。

### 数据库与规模

| 指标 | 随仓库提供的数据快照 |
| --- | ---: |
| 清洗后充电站记录 | 1,958 |
| DC 充电记录 | 433 |
| 按精确经纬度计算的 DC 位置代理 | 430 |
| 已接受的增强位置 | 225 |
| 增强位置覆盖率 | 52.33% |
| 成功关联 SA4 的记录 | 1,957 |

“精确经纬度位置”是可复现的位置代理，不等同于已经完全去重的物理充电站。数据库保存充电站、区域、增强属性和相应关系／约束。详细流程见 [数据集成说明](data-integration/README.md)。

## 第二阶段：事件与实时监控

### 充电行为和价格模拟

- 从第一阶段筛选已存在、坐标有效、功率为正且接口数为正整数的 DC 站点。
- 当前输入包含 427 个合格站点、1,622 个接口，其中城市站点 277 个、区域站点 150 个。
- 使用课程提供的生成器模型，基于时段分布、车型、电池容量、功率限制及随机抽样生成充电会话。
- 保留每次会话完整生命周期，包括跨越午夜的结束事件；按分钟生成电量、功率、电压、电流和 SOC 读数。
- 固定随机种子为 5339，默认模拟 2026-09-01 一天。根据真实 AEMO NSW1 批发价格计算模拟站点收费。

### 事件发布与处理

| 事件 | 用途 |
| --- | --- |
| `price_update` | 更新站点电价，只发布发生变化的价格 |
| `session_start` | 建立充电会话并标识接口占用 |
| `meter` | 更新累计电量、功率及充电曲线 |
| `session_end` | 记录会话结束并释放占用状态 |

事件保留站点、会话、接口、时间及事件 ID。按时间排序；同一时刻按价格、开始、读数、结束排序。MQTT 使用 QoS 1，发送间隔至少 0.1 秒。

接收端验证消息格式和字段，按事件 ID 去重，并保存原始回执及处理结果。对部分乱序事件执行暂存和后续核对，业务数据分写至价格、会话和电表读数表，避免每次查询都重新解析原始 JSON。

### 监控界面

- 在 Leaflet 地图上查看站点位置、价格、接口占用和运营商信息。
- 点击站点查看活动会话，切换会话以展示充电曲线。
- 展示站点累计电量、已完成会话数及历史使用情况。
- 保留已完成会话的曲线；空闲站点显示没有活动会话。
- 网页约每 1.5 秒向后端查询更新；地图瓦片、Leaflet 和 Chart.js 需要网络访问。

![站点动态监控演示](realtime-monitoring/evidence/live_popup_verified.jpg)

### 回放模式

- **短演示**：所有站点初始价格，加上两个城市站点各三个完整会话，共 614 条事件。
- **时间窗口**：选择指定时间范围内开始的会话，保留其完整开始、读数和结束事件，以及必要的价格上下文。
- **全量回放**：当前快照产生 136,991 条事件；按最小发送间隔，单次全量回放至少约 3.8 小时。

源时间按 UTC+10 解释，事件存为 UTC。事件时间与程序实际发送时间分开，因此回放可压缩模拟时间。

## 目录结构

```text
电车充电站实时监控平台/
├── README.md
├── docs/
│   └── PUBLICATION_VALIDATION.md
├── data-integration/
│   ├── 01_acquisition_cleaning_spatial/
│   ├── 02_external_augmentation_acquisition/
│   ├── 03_augmentation_matching_database/
│   ├── requirements.txt
│   └── README.md
└── realtime-monitoring/
    ├── code/                 # 生成、MQTT、存储、仪表板和 Notebook
    ├── config/               # Docker、Mosquitto、SQL 和 ER 图
    ├── inputs/               # A1 清洗结果、站点和 AEMO 缓存
    ├── outputs/database/     # 可直接启动的精简种子数据库
    ├── evidence/             # 原交付截图和验证摘要
    ├── requirements.txt
    ├── start.sh
    └── README.md
```

## 快速启动监控平台

安装 **Python 3.13** 和 Docker Desktop，启动 Docker Desktop 后执行：

```bash
git clone https://github.com/FanK0903/ev-charging-station-monitoring.git
cd ev-charging-station-monitoring/realtime-monitoring
./start.sh --short
```

脚本自动创建虚拟环境、安装依赖、生成数据并启动消息服务及仪表板。打开 `http://127.0.0.1:8765`。回放完成后页面继续运行，按 `Ctrl+C` 停止应用。

也可使用 Notebook 或时间窗口：

```bash
./start.sh notebook
./start.sh --replay-start 09:00 --replay-end 09:15
```

Notebook 入口为 `code/run_project.ipynb`，查看实时界面时先停在最后的 `project.stop()` 单元之前。时间窗口选择的是开始时间落入窗口的会话，并会继续发送该会话在窗口之后的结束事件。

容器方式默认使用短演示：

```bash
docker compose -f config/compose.yaml up --build
```

停止本项目的容器：

```bash
docker compose -f config/compose.yaml down
```

每次运行保存在独立的 `outputs/runs/<timestamp>/`，含数据集、数据库、发送／接收日志和摘要。首次安装依赖和构建容器需要网络。更多参数见 [监控运行说明](realtime-monitoring/README.md)。

## 重新执行数据集成

第一阶段原验证环境为 Python 3.14，建议与监控阶段分开使用虚拟环境：

```bash
cd data-integration
python3.14 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
jupyter lab
```

按顺序运行三个阶段的 Notebook，并将 Notebook 的工作目录设为所在目录：

1. `01_acquisition_cleaning_spatial/notebooks/person_a_pipeline.ipynb`
2. `02_external_augmentation_acquisition/notebooks/ocm_augmentation.ipynb`
3. `03_augmentation_matching_database/part_c_matching_validation_duckdb.ipynb`

公开仓库保留清洗结果、匹配输入、质量报告和运行种子，原始 Open Charge Map 响应及部分目录缓存不公开。重新执行 Open Charge Map 数据获取阶段时，需要通过环境变量 `OCM_API_KEY` 或交互输入提供自己的 API Key；仅运行监控平台不需要该 Key。首次安装 DuckDB spatial 扩展以及上游来源检查需要网络。

当前第二阶段输入与第一阶段清洗结果逐字节一致。若重新生成并核验第一阶段数据，应同时更新第二阶段清洗输入与种子数据库；操作见监控说明。匹配 Notebook 对审阅过的输入有固定哈希校验，替换来源后应重新核验匹配结果，不能直接假定原统计仍然成立。

## 验证记录与实现边界

原完整回放记录保存于 [full_replay_validation.json](realtime-monitoring/evidence/full_replay_validation.json)：136,991 条事件、4,041 个完整会话、122,931 条读数，累计模拟电量 102,512.451 kWh。这些是原交付验证结果；本次上传版本的检查单独记录于 [上传验证记录](docs/PUBLICATION_VALIDATION.md)。

Git 版本包含精简种子数据库，不包含原 212 MB 的完整回放数据库和重复生成的全量日志。种子数据库保留第一阶段数据和空的事件表，正常启动后重新生成事件并写入每次运行的数据库。

项目主要涉及数据工程、规则匹配、概率模拟和事件处理，未训练机器学习预测模型。仓库中的原始数据及第三方内容仍受各自来源的使用条款约束；本项目没有重新授予它们开源许可。

## 公开版本说明

该版本面向简历阅读与项目演示。移除了第三方联系人／用户评论原始缓存及无关自由文本，清空 Notebook 输出和非必要元数据。数据库仅包含公开站点基础信息与模拟业务结构，没有真实充电用户、车辆身份或支付记录。本机生成的 API 缓存和运行结果由 Git 忽略。源码中的公开数据地址、站点地理位置、接口路径与本地端口用于说明和运行功能。
