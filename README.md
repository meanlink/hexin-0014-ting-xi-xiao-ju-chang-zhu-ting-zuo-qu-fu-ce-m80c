# 听席 · 小剧场助听座区复测

柳岸社区小剧场由两名音响员和一名轮值审核员维护临时布置的助听环路。每次移动折叠席，工作人员要复测四个频段和背景噪声，给现场登记点提供本场可分配座区。过去按频段均值判断，易盖住单一弱频段，且旧布置的表会混入新场。

这个纯后端服务记录布局、座区和实测读数，用后台任务比较当次布置的参考扫频与各座区现场数据。管理员可以签发带读数快照的座区清单。变更布置或补录读数后，旧签发仍可追查，现场分配接口会要求重新测量和签发。

## 运行

```sh
cp .env.example .env
docker compose up --build --wait
curl http://127.0.0.1:18363/health
curl http://127.0.0.1:18363/openapi.json
docker compose exec backend python -m scripts.seed_demo
```

网关 18363，FastAPI 19363，PostgreSQL 17863，均只绑定本地接口。Redis 提供后台心跳。开发可用 Python 3.11 在 `backend` 安装 `requirements.txt`，配置项目名 `PROJECT_ID`、`DATABASE_URL`、`REDIS_URL` 和至少 32 字符的 `JWT_SECRET`，运行 `uvicorn main:app` 与 `python -m core.queue_worker`。用非演示环境时设置自己的密钥和数据库密码，正式账号可先通过同一 PostgreSQL 迁移后的用户表配置，关闭 `SEED_DEMO`。

| 账号 | 演示密码 | 动作 |
|---|---|---|
| admin | admin-hexin-demo | 布置、座区登记、签发、审计、开补测清单/领单/交回 |
| operator | operator-hexin-demo | 录入扫频和现场测次、提交后台画像、开补测清单/领单/交回 |
| viewer | viewer-hexin-demo | 查当前布局、画像、签发状态和现行分配名单 |

先在 `POST /auth/login` 带用户名和密码取得 bearer token。用种子房间 `willow` 读取 `GET /auditoriums/willow`，在 `POST /auditoriums/willow/profiles` 提交 `{"revision":1}`。等 `GET /jobs/{id}` 完成，确认 `front` 可以分配而 `wing` 需要复测。管理员签发通过区，值班人员调用 `GET /auditoriums/willow/releases/{id}/allocation` 领取名单。需要补测可开 `/auditoriums/willow/retest-lists` 并按回执交回离线读数。后台结果、拒绝原因和签发历史均保留。

## 算法和目录

`backend/domain` 包含布置、读数、频段画像和签发模块。`backend/migrations` 用 PostgreSQL 验证外键、版次和测量范围。`backend/core` 提供 FastAPI 认证、角色依赖、请求审计和数据库任务队列，`gateway` 提供 Nginx 代理。

- 按当前布置取至少 8 条分散的参考扫频及各区最新实测。四个频段各以中位数和四分位距归一，再保留 2 个主成分。
- 比较标准化输入与重建向量的均方根误差。参考残差 P95 加 0.35 为演示阈值。弱频段和高背景噪声另行记录，联合作为复测证据。
- 开门前一次测不完所有座区时，音响员在 `/auditoriums/{room}/retest-lists` 给一个次数上限（`quota`）开补测清单：画像里仍需复测的座区按离复测线由近到远排好，每次领一个，领走即占名额；补录参考扫频出更新的同版画像后，未领的自动重排；名额用完、没有可派座区或布置改版即停派，等已领的单交回才结单。
- 离线测完凭领单回执 `/returns` 交回：同一回执重试不重复记测次；读数按清单版次落库，换布置后才交回的读数归旧单，不进新场画像。
- 布置改版、补录测次、样本不足和没有测次均以可检查的 4xx 或后台失败表达。种子采用可复现随机数。
- 角色取值由 `001_core.sql` 和路由权限依赖定义，读数类型见 `011_loop_readings.sql` 和 `reading_input.py`。画像判定见 `coverage.py`。
- 阈值是小剧场演示设定。实际场地需使用独立实测值和校验口径评估。

采用仓库内 [MIT 许可证](LICENSE)。
