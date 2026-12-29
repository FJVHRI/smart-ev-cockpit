# 智能座舱接口回归

[Postman 集合](./Api.json)按五组业务场景组织，包含 **33 个接口、45 次请求、90 项断言**。接口按 HTTP 方法和路径模板去重。重复操作、异常分支和带参数查询不另计接口。

## 本次执行结果

Windows 本机使用独立的 SQLite 临时库。Python 3.12.14 通过 17 项 HTTP 集成测试，Newman 6.2.3 在 Node.js 24.22.3 下按顺序执行集合。以下为该次 Newman 运行的结果摘录。

| 项目 | 执行 | 失败 |
| --- | ---: | ---: |
| 迭代 | 1 | 0 |
| 请求 | 45 | 0 |
| 测试脚本 | 45 | 0 |
| 前置脚本 | 1 | 0 |
| 断言 | 90 | 0 |

本次执行耗时 4.1 秒。预期的 400 和 409 响应也有断言，例如拒绝缺少签名的维修单和重复启动充电。耗时仅记录单次本机执行，不能据此推断生产吞吐量。另在同一测试库连续运行两轮，180 项断言全部通过，并验证原始城市已恢复。

## 本地复测

在项目根目录执行以下命令。两个脚本都会在本机随机端口启动 Python 服务，用 `COCKPIT_DB` 指向临时文件，并在退出时停止服务、清理测试库。无需提前启动前端。

| 测试路径 | 命令 | 依赖 |
| --- | --- | --- |
| Python 集成测试 | `python tests/test_api.py -v` | Python 3.9+ 标准库 |
| Postman 集合 | `python tests/run_newman.py` | Python 3.9+ 和可执行的 Newman |

如未安装 Newman，可在联网环境执行 `npm install -g newman@6.2.3`。也可通过 `python tests/run_newman.py --newman <路径>` 选择已有的可执行文件。完成安装后，测试仅需访问本机。

**用 Postman 图形界面演示**时，先在单独的 PowerShell 窗口启动一份专用后端。

```powershell
$env:COCKPIT_DB = Join-Path $env:TEMP "cockpit-postman.sqlite3"
python run.py --port 8876
```

1. 导入 `docs/Api.json`。在集合变量中将 `baseUrl` 设为 `http://127.0.0.1:8876/api`。如已设置同名环境变量，也要修改或禁用它。
2. 用 Collection Runner 按默认顺序运行整个集合，迭代次数选 1，延迟设为 0。第一项生成车牌、预约日期和幂等键，后续测试从响应提取车辆、充电桩、工单和维修方案的 ID。仅运行单个文件夹可能缺少变量。
3. 结果页检查失败数和具体断言。演示完成后按 Ctrl+C 停服，再关闭该终端。手动模式的测试库会保留，便于查验历史。

集合会新增车辆、充电桩、充电记录和两笔工单，并切换一次城市再恢复。请避免直接对日常演示库运行。所有车主、电话、笔迹和支付均为测试数据。

## 接口索引

以下路径均以 `/api` 为前缀。`{v}`、`{c}`、`{o}` 分别表示车辆 ID、充电桩 ID 和工单号。POST 使用 JSON 对象。成功返回 200 和 JSON 数据，错误体含 `message`，参数错误、资源不存在和业务冲突分别使用 400、404、409。

| 业务 | 方法与路径 | 核心校验 |
| --- | --- | --- |
| 就绪检查 | `GET /health` | 返回 ok |
| 城市列表 | `GET /weather/cities` | 支持天津和北京 |
| 当前天气 | `GET /weather/current`、`POST /weather/current` | 温湿度范围、切换城市、拒绝无效城市 |
| 七日预报 | `GET /weather/forecast` | 七个连续日期与主屏数据一致 |
| 车库 | `GET /vehicles`、`POST /vehicles` | 新车入库，重复车牌冲突 |
| 单车状态 | `GET /vehicles/{v}` | 车牌、电量与续航范围 |
| 车辆参数 | `GET /vehicles/{v}/specs` | 六组非空字段 |
| 持续状态 | `POST /vehicles/{v}/lock`、`POST /vehicles/{v}/windows`、`POST /vehicles/{v}/trunk` | 解锁、打开及恢复 |
| 瞬时操作 | `POST /vehicles/{v}/horn`、`POST /vehicles/{v}/lights` | 控制对象正确 |
| 控制记录 | `GET /vehicles/{v}/events` | 解锁等操作留痕 |
| 充电桩 | `GET /chargers`、`POST /chargers`、`GET /chargers/{c}` | 新增、占用和释放 |
| 启停 | `POST /vehicles/{v}/charging/start`、`POST /vehicles/{v}/charging/stop` | 启动、重复启动、停止 |
| 充电状态 | `GET /vehicles/{v}/charging` | 电量、功率与时间 |
| 充电记录 | `GET /vehicles/{v}/charging/history` | 充电桩与终止状态 |
| 维保选项 | `GET /service/stations`、`GET /service/plans` | 按城市筛选、核价所需的单价和工期 |
| 维保预约 | `GET /service/orders`、`POST /service/orders` | 按车查询、签名校验、重复提交 |
| 工单详情 | `GET /service/orders/{o}` | 签名和车牌与提交时一致 |
| 支付与取消 | `POST /service/orders/{o}/pay`、`POST /service/orders/{o}/cancel` | 支付后已预约，取消后已取消 |
| 统计数据源 | `GET /analytics/owners`、`GET /analytics/cars`、`GET /analytics/violations` | 车主、车辆、违章记录之间的关联字段 |
| 分组统计 | `GET /analytics/summary` | 通过三个原始接口重新计算并逐项比对 |

## 已修复的接口缺陷

以下四项在本地开发版复现并完成修复，均已加入 [Python 回归测试](../tests/test_api.py)。车控测试使用初始状态为上锁的模拟车辆。复核重复键时应直接发送 JSON 原文，构造普通字典会丢掉前面的同名字段。

| 编号 | 复现请求 | 修复前的表现 | 原因与修复 | 复测 |
| --- | --- | --- | --- | --- |
| API-01 | `POST /api/chargers`，提交 `{"name":"测试桩","location":false}` | 200，充电桩被创建且地址默认为家庭车位 | 原逻辑将所有假值当作缺失。改为仅在字段缺省时使用默认值，并校验地址类型 | 400，桩列表不变 |
| API-02 | `POST /api/vehicles/1/lock`，提交 `{"locked":false,"extra":NaN}` | 200，非法数值随请求通过并解锁 | Python 的 JSON 解析默认接受非有限数。读入阶段检查所有数值 | 400，车辆仍上锁 |
| API-03 | 同一车锁接口提交 `{"locked":false,"locked":true}` | 200，只执行最后一个值 | 重复键在转成字典时被覆盖。解析时对照原始键值对数量，拒绝重复键 | 400，无新增控制日志 |
| API-04 | `PUT /api/vehicles/1` | 返回 HTML 501，前端无法展示 JSON 错误消息 | 默认处理器接管了未实现的方法。统一处理 PUT、PATCH 和 DELETE | 405，返回带 `message` 的 JSON |

## 关键回归场景

| 风险 | 操作 | 通过标准 |
| --- | --- | --- |
| 状态仅保存在内存 | 换城市、开锁、预约，重启后连接同一 SQLite 文件 | 三项变更可查 |
| 无效城市污染副屏 | 提交不存在的城市，再读取当前城市 | 返回 400，原城市不变 |
| 误把字符串当作布尔值 | 发送 `{"locked":"false"}` | 拒绝请求，车辆仍上锁 |
| 同桩重复占用 | 两台车同时请求同一充电桩 | 一次成功、一次冲突，仅一台车充电 |
| 到达目标仍占桩 | 180 kW 模拟桩从 78% 充到 79%，省略停止操作 | 自动停止并归档，释放充电桩 |
| 预约重试生成多单 | 四个并发请求使用相同内容与幂等键，再修改时间复用该键 | 只新增一单，修改后的请求返回 409 |
| 预约时段重复占用 | 用不同幂等键预约同一车辆与时刻，再取消原单重试 | 取消前冲突，取消后可预约 |
| 签名缺失 | 分别提交空串、无效文件、透明空白图 | 全部拒绝 |
| 报价或支付状态不一致 | 选两项维修，客户端填写总价 1 元，随后模拟支付两次 | 服务端核价 1760 元、工期 2 天，最终状态均为已预约 |
| 多车和重复违章产生偏差 | 关联车主、车辆和违章表，按车辆 ID 去重 | 90 后 64 辆车中 20 辆违章。独立四舍五入得 31.3% 和 68.8%，合计 100.1% 属舍入差异 |

这十项记录回归检查点，实际复现的接口缺陷单列于上节。测试范围限于本地模拟业务。页面交互、真实车辆通信及第三方支付仍需各自的验证环境。
