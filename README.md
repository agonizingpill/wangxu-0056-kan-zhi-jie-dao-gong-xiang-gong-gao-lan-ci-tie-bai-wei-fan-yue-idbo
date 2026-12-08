# 刊值 · 街道共享公告栏磁贴摆位翻阅计量

文苑街角由四位社区人员轮管共享公告栏。常规活动贴和服务贴争抢视平位置，手工翻阅登记需要考虑进出客流，审批换人后容易倒置贴出顺序或压住应急磁槽。系统保存许可、物理槽宽、翻阅计量及回收凭据，用计数模型预估版位表现，签贴仍受次序、有效窗、槽位和实物冲突约束。数据为合成演示。

| 角色 | 职责 |
|---|---|
| operator | 开展示计划、估计、实物回收与计数 |
| admin | 登许可、参考计数、审签实物挂条 |
| viewer | 查看许可、版位模型和回收记录 |

1. 08:30 查看 `WY-STREET` 四条磁轨，`RAIL-911` 留应急。
2. 08:35 核对 `NOTE-A11` 与 `NOTE-A12` 的许可到点。
3. 08:40 按 160 位经过者建立展示计划。
4. 08:43 计算视平、中位及边缘位置的预期翻阅。
5. 08:45 对照早贴顺序先签 A11，普通贴不得占预留架。
6. 10:00 回收 A11 的实物、160 人和 32 次计数。
7. 10:03 更新 A12 模型后择可用宽槽，保留其新数据摘要和签号。
8. 11:00 回写 A12 的回收时钟和计数。

## 启动与使用

```sh
cp .env.example .env
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
```

查 `docker compose port gateway 80`、 `GET /health` 和 `GET /openapi.json`。 `POST /auth/login` 接受 `username`、`password`，之后用 Bearer Token。演示 `admin`、`operator`、`viewer` 的密码分别为 `admin-wangxu-demo`、`operator-wangxu-demo`、`viewer-wangxu-demo`。

从 `GET /street-boards/WY-STREET` 读许可和槽。使用 `POST /placement-plans` 建档，在该档的 `/count-forecast` 下提交作业，`GET /jobs/{id}` 查询。管理员调用 `/mounting` 领实物批准，值班 `/returns` 登回收，`GET /placement-plans/{code}` 回读完整记录。

| 技术 | 作用 |
|---|---|
| Python 3.12 / FastAPI | 许可、物理槽、挂条和计数 |
| SciPy / NumPy | NB2 极大似然 |
| PostgreSQL | 持久版位、计数和回收 |
| Redis / Nginx | 心跳和 API 代理 |
| Docker Compose | 五服务 |

三端口、数据库、JWT 与 demo 开关见 `.env.example`。初次可覆写 `DEMO_ADMIN_PASSWORD`、`DEMO_OPERATOR_PASSWORD`、`DEMO_VIEWER_PASSWORD`。本机进入 `backend/` 安装依赖，用 `DATABASE_URL`、`REDIS_URL`、`JWT_SECRET`、`PROJECT_ID` 运行 `uvicorn main:app` 和 `python -m core.queue_worker`。

## 模型

拟合负二项 NB2，偏置项取经过人数除以 100 的对数，自变量为槽高、告示类别与雨天。离散系数与回归值使用加轻量正则的极大似然，保留历史摘要、样本数与系数。一次完好并按时回收的计数补进新一轮拟合。迟收事实保留但排除训练。签帖须使用当前训练集。登记读数不设上限截断，同一槽连续三班翻阅率高于自身基线两成时下一份候选把它列前，单班尖峰不翻动排序；同班同槽补交按 `source_ref` 幂等去重，已发出的候选快照不被迟到的补录改写。枚举 `Category`、`Visibility` 见 `backend/domain/contracts.py` 与迁移 010。MIT License，见 [LICENSE](LICENSE)。

## 目录结构

```text
├── backend/                      FastAPI 应用、业务处理和后台任务
│   ├── main.py                   应用入口，注册 API 路由并在启动时执行数据库迁移
│   ├── Dockerfile                构建 API 和 worker 共用的 Python 镜像
│   ├── requirements.txt          Python 依赖清单
│   ├── core/                     运行配置、权限、数据库、审计与任务队列
│   │   ├── config.py             读取数据库、Redis 和应用运行配置
│   │   ├── auth_routes.py        登录和身份查询接口
│   │   ├── jobs.py               后台任务入队与状态查询
│   │   └── queue_worker.py       从 PostgreSQL 取任务，执行后记录结果并更新 Redis 心跳
│   ├── domain/                   公告栏磁槽、许可审批、客流与翻阅计量、贴出回收
│   │   ├── routes.py             业务 API 的路由入口
│   │   ├── flip_history.py       登记翻阅量与客流观测
│   │   ├── negative_binomial.py  用负二项模型预估版位翻阅量
│   │   ├── slot_policy.py        核对磁槽占用、应急槽和张贴窗口
│   │   ├── mounting.py           核验并记录现场张贴
│   │   ├── tasks.py              为 worker 注册本项目的异步任务
│   │   └── seed.py               准备业务演示数据
│   ├── migrations/               按编号执行的 PostgreSQL 迁移，覆盖公告栏资源、翻阅试验和贴出记录
│   │   └── 001_core.sql          创建账号、审计事件和任务队列表
│   ├── scripts/                  演示环境初始化命令
│   │   └── seed_demo.py          初始化演示账号并导入业务样例
│   └── tests/                    估算入口回归测试：读数上限、抬升排序、尖峰稳定、幂等补交与 20k 性能
├── gateway/                      Nginx 网关配置
│   └── default.conf              转发 HTTP 请求到 API，并限制登录频率
├── .env.example                  本地启动所需的环境变量示例
└── docker-compose.yml            编排网关、API、worker、PostgreSQL 与 Redis
```
