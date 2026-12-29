# 驭境智联 · 智能座舱与充电管理

基于 2024 年天津市职业院校技能大赛「移动应用设计与开发」赛题的本地复现。Vue 3 负责响应式界面，Python 提供 JSON 接口，SQLite 保存状态。编译产物、图像和图标全部在项目内，断开外网也能演示。

[两分钟操作视频](docs/demo.mp4) · [操作手册](docs/操作手册.md) · [下载运行包](https://github.com/FJVHRI/smart-ev-cockpit/archive/refs/heads/main.zip) · [接口测试](docs/API测试.md) · [浏览器测试](docs/界面测试.md)

![车辆总览](docs/images/home.png)

## 在本机运行

下载并完整解压项目，或使用 `git clone https://github.com/FJVHRI/smart-ev-cockpit.git`。在 Windows 上双击下列脚本之一，保持终端窗口打开。需要带 SQLite 的 Python 3.9 或更高版本和现代浏览器。日常运行无需安装 Node、前端依赖或第三方 Python 包。

| 入口 | 用途 | 数据 |
| --- | --- | --- |
| `启动.cmd` | 平时开发或继续上次演示，默认打开 http://127.0.0.1:8765/ | 自动创建 `data/cockpit.sqlite3`，重启保留 |
| `全新演示.cmd` | 每次从初始电量 78% 和天津天气开始，随机选择独立端口 | 每次新建临时库，正常按 Ctrl+C 退出时清理，日常库保持原样 |

也可直接在项目根目录运行 `python run.py --open` 或 `python run.py --demo --open`。Linux 和 macOS 环境可使用 `python3`。若端口冲突，指定 `--port 8876` 或在 Windows 运行 `启动.cmd -Port 8876`。浏览器需通过终端打印的地址访问，直接打开 HTML 文件无法执行本地接口。

## 可以演示什么

| 模块 | 推荐操作 | 关键实现 |
| --- | --- | --- |
| 车辆总览 | 开锁后刷新，再点铃铛查看记录。点车辆信息查看六组参数 | [Home.vue](src/Home.vue)、[vehicles.py](server/vehicles.py) |
| 智能充电 | 添加车辆或桩，设置目标，启动后刷新，停止并看记录 | [Charge.vue](src/Charge.vue)、[store.js](src/store.js) |
| 座舱天气 | 打开天气副屏，在主屏从天津切换到北京 | [Weather.vue](src/Weather.vue)、BroadcastChannel 与定时读取 |
| 维保服务 | 先预约常规保养，再选两项维修，签名、模拟支付、回查工单 | [Service.vue](src/Service.vue)、[service.py](server/service.py) |
| 数据分析 | 切换百分比与车辆数，展开明细检验舍入 | [Analytics.vue](src/Analytics.vue)、[catalog.py](server/catalog.py) |

## 本地架构

```mermaid
flowchart LR
  A[车主页面] --> R[Vue 请求层]
  B[天气主屏] --> R
  B -. 通知重读 .-> C[独立天气副屏]
  C --> R
  R -->|HTTP + JSON| D[Python 本地服务]
  D <--> E[(SQLite)]
  D --> F[天气与交通样本]
  T[Newman / Python 回归] --> D
```

- [请求层](src/api.js)统一处理 JSON、5 秒超时和错误提示。API 断开时，已加载的页面可读取部分本机缓存。恢复连接后刷新状态，离线写操作不会排队补发。停止 Python 服务后也会停止页面托管。
- [本地服务设计](server/README.md)说明事务、索引、幂等、充电进度计算和统计口径。接口以赛题文字自行设计，未对接赛方服务器，字段与路径见[本地接口表](docs/API测试.md)。
- 交通分析用独立样本。车库中新增车辆不会改变分析总体。天气数值为固定样本，预报日期随系统日期更新。车辆图片和参数共用示意模板。车辆、充电桩和天气图由图像生成工具制作，品牌与数据均为虚构。
- 演示覆盖桌面、手机布局和独立副屏。代码只监听本机，适合用浏览器设备模拟和双窗口展示。未生成 Android APK、鸿蒙 HAP、微信小程序或原生双屏驱动。未接入车载设备、商业支付或真实气象服务。请只填写虚构资料与模拟签名，SQLite 属于本地明文文件。

## 修改源代码

项目已包含 `dist/`。只在修改前端或运行界面测试时需要 Node 和 pnpm。本次构建使用 Node 24、pnpm 11、Vite 7。首次安装开发依赖需要联网或本机已缓存依赖。

```sh
pnpm install --frozen-lockfile
python run.py
```

另开终端运行 `pnpm dev`，开发服务器会把 `/api` 转发给本机的 8765 端口。需要切换后端时，在项目根目录新建 `.env.local` 并设置 `VITE_API_BASE=http://127.0.0.1:8876/api`，重启 Vite。生成标准离线包前移除自定义地址并运行 `pnpm build`。

## 回归测试

| 命令 | 本次实测 | 说明 |
| --- | --- | --- |
| `python tests/test_api.py -v` | 17 项通过 | 使用 Python 标准库，包含并发请求、异常参数、持久化与统计核算 |
| `pnpm test` | 8 项通过 | 使用 Playwright 和本机 Edge，覆盖手机布局与双窗口同步 |
| `python tests/run_newman.py` | 33 个接口，45 次请求，90 项断言通过 | 需 Newman 6.2.3，可直接导入 [Api.json](docs/Api.json) 到 Postman |

测试脚本各自启动隔离的临时数据库，不会写入日常库。手动使用 Postman 时请按[复测说明](docs/API测试.md)单独启动测试服务。
