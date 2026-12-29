# Hotel 服务：本地业务流程

当前实现对应 `api/hotel.openapi.yaml` 的三个业务接口：搜索、详情、创建预订，另外提供健康检查。使用示例酒店和内存库存。

## 1. 每层负责什么

| 文件 | 职责 |
| --- | --- |
| `app/domain/hotel.py` | 酒店的编号、名称、城市。 |
| `app/domain/hotel_offer.py` | 住宿选项的编号、所属酒店、房型。 |
| `app/domain/reservation.py` | 成功预订的编号、旅客、住宿选项、日期和状态；沿用普通 `__init__` 写法。 |
| `app/domain/errors.py` | 区分“选项不存在”和“选项存在但没房”。 |
| `app/repositories/hotel_repository.py` | 管理内存中的酒店、选项、每日库存和预订。 |
| `app/services/hotel_service.py` | 检查业务规则，决定能不能入住、能不能预订。 |
| `app/schemas.py` | 规定 HTTP 请求、成功响应和错误响应的数据结构。 |
| `app/bootstrap.py` | 准备示例数据，将 Repository 交给 Service。 |
| `app/main.py` | 接收 HTTP 请求，调用 Service，把结果转换成 HTTP 响应。 |

`main.py` 中的 `offer_response()` 和 `error_response()` 是两个普通的辅助函数，分别统一住宿选项字段和错误格式。它们没有 `@app.get` 或 `@app.post`，不是 HTTP 接口。

`StayDate` 仍然表示 Python `date`，额外检查外部输入是否为 `YYYY-MM-DD`。`Annotated[..., Query(...)]` 把日期类型、格式检查和网址参数名称一起交给 FastAPI。

## 2. 启动

从仓库根目录执行：

```bash
cd services/hotel
source .venv/bin/activate
python -m pip install -r requirements.txt -r ../../requirements-dev.txt
python -m uvicorn app.main:app --reload --port 3002
```

没有虚拟环境时，先在 `services/hotel` 中执行 `python3 -m venv .venv`。

- 交互文档：http://127.0.0.1:3002/docs
- 健康检查：http://127.0.0.1:3002/health

## 3. 可以验证的完整流程

示例酒店是 Munich 的 Isar Hotel，编号 `H001`。

| 选项 | 房型 | 2026-12-10 库存 | 2026-12-11 库存 |
| --- | --- | --- | --- |
| `O001` | standard | 2 | 0 |
| `O002` | deluxe | 1 | 1 |

日期是固定演示数据。当前没有“必须预订未来日期”的规则；正式日期政策尚未确定。

1. 搜索 `Munich`，入住 `2026-12-10`，退房 `2026-12-12`：只返回 `O002`。
2. 从搜索结果选择 `O002`，记住它的 `offerId`；选择本身不需要额外请求。
3. 提交下面的预订：返回 `201` 和新的 `reservationId`。
4. 再搜索相同日期：返回 `{"offers": []}`。
5. 再提交相同预订：返回 `409`，不产生第二笔预订。

主流程是“搜索 → 选择 → 预订”。详情接口是可选查询入口：预订前查询
`O002` 的 `availableForStay` 为 `true`，售罄后仍返回 `200`，但该字段为
`false`。创建预订时始终重新检查库存，不依赖客户端是否查询过详情。

```bash
curl -i -X POST http://127.0.0.1:3002/hotel-reservations \
  -H 'Content-Type: application/json' \
  -d '{
    "travellerId": "traveller-001",
    "offerId": "O002",
    "checkIn": "2026-12-10",
    "checkOut": "2026-12-12"
  }'
```

每次预订一间房，入住日算一晚，退房日不占用库存。`O001` 可以预订 `2026-12-10` 到 `2026-12-11`，因为这次只住 10 日这一晚。

## 4. 预订为什么不会重复卖掉最后一间房

`HotelService.create_reservation()` 按顺序：

1. 检查旅客编号。
2. 获取仓库共享的锁。
3. 检查选项、日期和每晚的最新库存。
4. 创建 `Reservation`，在库存副本上逐晚减一。
5. 将预订和新库存一起交给 Repository 保存。
6. 释放锁，返回预订。

锁覆盖“检查到保存”的整个过程，同一仓库的其他预订请求需要等待。仓库使用 `RLock`，允许同一线程在 Service 和 Repository 中重复进入这把锁。仓库的库存读取也使用同一把锁。

无效输入、找不到选项、任何一晚没房，都会在保存前拒绝。库存副本准备或保存准备失败时，不会提前扣掉实际库存。这个内存实现不提供数据库事务或进程崩溃后的恢复保证。

## 5. 状态码

| 场景 | HTTP 状态码 | 错误码 |
| --- | --- | --- |
| 搜索、详情或健康检查成功 | 200 | — |
| 创建预订成功 | 201 | — |
| 搜索或详情参数缺失、格式错误、日期顺序错误 | 400 | `INVALID_SEARCH_REQUEST` |
| 预订字段缺失、空白、格式错误、包含额外字段或日期顺序错误 | 400 | `INVALID_RESERVATION_REQUEST` |
| 指定的住宿选项不存在 | 404 | `OFFER_NOT_FOUND` |
| 创建预订时至少一晚没有空房 | 409 | `ACCOMMODATION_UNAVAILABLE` |

错误统一返回 `{"error": {"code": "...", "message": "..."}}`。
请求格式错误由 FastAPI 的异常处理函数转换；业务错误由接口中的 `try/except` 转换。

## 6. 运行测试

在 `services/hotel` 目录执行：

```bash
python -m pytest tests -q
python ../../scripts/validate_api.py
```

测试包括搜索/详情、输入校验、逐晚扣库存、退房夜排除、失败不修改库存、保存失败、以及十个并发请求争抢最后一间房。新增 API 测试每次使用全新的 Service，避免测试之间共用已扣减的库存。

并发验证覆盖两层：

- Service 层：十个线程通过共享仓库的两个 Service、两个指向同一房型的选项争抢库存，必须只有一笔预订成功。
- API 层：十个线程通过 FastAPI TestClient 并发提交预订，必须得到一个 `201` 和九个 `409`，只保存一笔预订，两晚库存都为零，其他房型库存不变。这是进程内 API 集成测试，不是实际网络压测。

单独运行这两项测试：

```bash
python -m pytest tests/test_hotel_reservations.py tests/test_hotel_reservation_api.py -k ten -v
```

本地验证记录（2026-12-29，Python 3.13.5）：Hotel 测试共 70 项通过，新增
API 并发测试单独执行也通过；Hotel 和 Flight 两份 OpenAPI 校验通过。
远程 CI 需在推送后另行核实。这些结果不代表多进程或数据库事务验证。

## 7. 当前边界

- 只使用内存：重启、代码热重载都会恢复示例数据并清空预订。
- 运行一个 Uvicorn worker。线程锁只保护同一进程内共享的仓库，不支持多 worker、多容器共享库存。
- `travellerId` 是演示标识，没有身份认证或预订归属校验。
- 重复 POST 不是幂等请求；仍有库存时可能生成不同的预订。
- 本轮完成当前 Hotel API 契约，不包含取消、预订历史接口、付款、Flight、组合预订、数据库或云部署。
- `/health` 只检查 HTTP 响应，不检查数据库等外部依赖。

后续接入 PostgreSQL 时，需要把并发控制和原子保存落实为数据库事务，再支持多个进程或多个实例。
