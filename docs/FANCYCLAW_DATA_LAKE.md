# Tongyu 账号数据转换与入湖

将已有 Tongyu Brain 账号 JSONL 导出（字段版本 1 或 2）转换为 FancyClaw
v2.3 的七表结构，生成账号隔离的 Spark SQL，并提供暂存上传、Trino 发布和最终读回核验命令。
转换器不调用模型，不修改 Brain，也不启动训练或生成评测分数。

## 当前状态和边界

2026-12-17 已完成两项实际部署验收：

- `mengfei` 截至 2026-12-11 的冻结导出共 88 条源记录，已按契约转换，
  上传 111 条去重暂存事件，并发布 7 张账号独立的规范表。
  三张有数据的表分别为训练样本 6 行、运行事实 15 行、运行指标 2 行；
  其余四张表按实际来源保持为空。七表结构和完整字段均已通过 Trino 与数据湖业务 API 读回核验。
- 202 上已部署 `mengfei` 的“简单聊天流”持续自动入湖，真实调用已通过完整内容、
  哈希及关联字段核验，重复请求返回同一记录。网页登录与会话失效后的重新登录也已实测。

本阶段持续接入仅覆盖下文的新入口及其 API。其他账号、其他智能体、平台页面直接发起的调用，
以及新增外部调用自动生成下一批 FancyClaw 七表，均不在已部署范围内。
智能体反向查询数据湖尚未提供。

离线转换、暂存上传、去重重试和暂存内容读回已验证。最终七表可以通过具备权限的
Trino 服务发布，完成状态以实际读回核验为准。网页业务会话与 Trino 网关的 SSO
会话分别保存；连接后会检查当前用户和完整暂存批次，确认是目标数据湖后才写表。

数据湖的通用 `split` 组件只生成脚本；调度成功不代表实际写表，网页立即执行 SQL
和 PySpark 接口仅支持只读处理。使用下方 Trino 发布命令，或者在已授权 Spark
环境执行生成的三个 SQL 脚本，再运行 `verify`。代码合并不能代替发布和核验。

旧的 `diagnostics.fancyclaw_publish --action publish` 遇到服务器明确返回“全是空转桩”时会报错，并保存
`publication-blocker.json`。其他情况下，它的返回值也仅表示提交了流水线；最终完成状态
以 `verify` 生成的 `verification.json` 中的 `upload_completed` 为准。

## 数据约定

- 同一批次只接受一个账号；源文件 SHA-256 标识冻结快照，样本 ID 和重试事件 ID 可复现。
- 同一会话或任务整体划入训练或测试集合；存在明确评测来源的会话不进入训练和测试。
  小批次可能全部落入训练集合，不为填满测试表重新划分数据。
- 对话使用实际保存的轮次；任务的指令与最终结果标记为任务级重建，不冒充完整模型提示。
- 缺失的推理内容、费用和评测分数保留 NULL；未采集的指标有对应状态，不用零冒充缺失。
  运营事实按终态模型调用尝试统计，包括失败后的重试；没有评测来源时两张评测表为空。
- 源记录和常见凭据字段经过脱敏。自由文本仍可能包含业务数据，输出文件不随代码提交。
- `fancyclaw_schema.json` 保存 2026-12-11 的实际表结构：运行事实为 49 列，含新增费用字段；
  训练/测试的 `implicit_negative_flag` 为 VARCHAR，评测案例的 `reserved_final` 为 BOOLEAN。
  平台变更字段后需先更新契约；最终校验会检查列名、顺序和类型。

## 执行方式

以下命令从仓库根目录开始，使用已安装 `brain/requirements.txt` 的 Python 环境。
`/path/to/source.jsonl` 是已有的账号导出；输出目录必须不存在。

```bash
cd brain
python -m tongyu_brain.fancyclaw_export \
  --input /path/to/source.jsonl \
  --output ../artifacts/fancyclaw-account
python -m diagnostics.fancyclaw_publish \
  --bundle ../artifacts/fancyclaw-account \
  --prefix tongyu_account \
  --action prepare
```

`prepare` 只生成本地计划、暂存请求和 `publish-gold.sql`、`publish-ops.sql`、
`publish-eval.sql`，不访问数据湖。使用独立的 `tongyu_<account>` 前缀；例如
`tongyu_account` 对应暂存表 `silver.tongyu_account_import_v1` 和
`gold.tongyu_account_train_samples_v1` 等七张结果表。
Spark SQL 使用配置好的 `dl` Iceberg catalog，Trino 查询使用 `iceberg` catalog。
已有 `ds_*` 表仅用于读取空表结构，写入只针对指定账号前缀的结果表。
`INSERT OVERWRITE` 将这些结果表替换为当前快照，因此一个前缀应由单个快照发布流程管理。

### 通过 Trino 发布七表

`diagnostics.fancyclaw_trino_publish` 使用已授权 Trino 网关的独立私有 cookie 文件
（权限 `0600`），以及与 SSO 登录一致的用户名。以下命令在 `brain/` 下运行：

```bash
python -m diagnostics.fancyclaw_trino_publish \
  --bundle ../artifacts/fancyclaw-account \
  --prefix tongyu_account \
  --trino-origin https://your-trino-host \
  --trino-user YOUR_USER \
  --cookies /private/path/trino-cookies.json \
  --action publish
```

发布前逐条比对暂存事件的 ID、账号、批次、记录类型和完整内容，并核对七张模板表的
列名、顺序和类型。入湖事件信封的 `event_time` 在当前服务中按 UTC 存储且可能截去
小数秒；预检查会单独报告这个差异。最终表取值来自严格比对的 `record_payload`，
不会使用这个经过截断的信封时间替换原始字段。

工具只创建指定前缀的表，保留 DATE、微秒时间戳及分区定义，不复制公共模板表的存储路径。
已有表内容完全一致时跳过，正确结构的空表允许补写，其他差异会在写入前阻断。
无来源的评测、反馈或测试表仍按契约建为空表，不生成虚假数据。

每个前缀应由一个发布流程管理。本机文件锁阻止同一 bundle 并发执行；跨主机或不同
bundle 的前缀所有权需由部署方保证。每条 DDL/DML 的查询 ID 与状态保存在
`trino-publication/`；HTTP 断开导致结果未知时停止，不自动重发写入。先在 Trino 中确认
原查询结果，再处理对应的本地回执。已完成发布的重复运行会核对并跳过七张表。

`trino-verification.json` 保存 Trino 读回结果。再运行下方旧工具的 `--action verify`，
可通过网页业务 API 独立核对同一批次。七表结构和全部字段均一致、暂存事件唯一性满足
要求时，`verification.json` 中 `upload_completed` 才为 `true`。

Trino 连接按[官方客户端协议](https://trino.io/docs/current/develop/client-protocol.html)
读取全部结果页并检查终态错误；SQL 表属性遵循
[Iceberg connector](https://trino.io/docs/current/connector/iceberg.html) 文档。

### 旧的调度提交与 Spark 执行方式

如需通过已授权的数据湖网页会话上传暂存数据，准备一个私有 JSON cookie 文件，
内容是 cookie 对象数组，每个对象含 `name`、`value`、`domain`、`path`。
会话过期需先重新登录；口令和 cookie 不写入代码或流水线定义。

```bash
python -m diagnostics.fancyclaw_publish \
  --bundle ../artifacts/fancyclaw-account \
  --prefix tongyu_account \
  --origin http://your-data-lake-host:port \
  --cookies /private/path/lake-cookies.json \
  --action publish
```

暂存请求包含脱敏源记录和转换结果，单批上限为 20,000 条事件、10 MiB。
同一冻结快照重复上传使用相同事件 ID；暂存被拒绝时不提交流水线。
不要因命令报出最终写表阻塞而反复创建流水线；先检查暂存回执，再由维护人执行
对应批次的三个 SQL 文件。**SQL 的实际 Spark 执行需要数据湖环境，尚未作为本地测试的一部分验证。**

维护人执行完成后，使用相同快照、前缀和有效会话验收：

```bash
python -m diagnostics.fancyclaw_publish \
  --bundle ../artifacts/fancyclaw-account \
  --prefix tongyu_account \
  --origin http://your-data-lake-host:port \
  --cookies /private/path/lake-cookies.json \
  --action verify
```

`verify` 检查七张结果表的实际列名、顺序、类型、行数和每行所有字段，包括 NULL 与时间戳，
并检查暂存批次总数及事件 ID 唯一性。表不存在、内容不同或结构不同均不能通过。
当前单表全量比对支持少于 5,000 行；达到上限时拒绝报告成功，需要扩展分页核验。

## 离线回归

```bash
cd brain
python -m unittest discover -s tests -p 'test_fancyclaw*.py' -v
```

测试使用人工构造的临时数据和模拟数据湖，不携带真实账号凭据，也不会触发在线写入。

## 智能体中台调用结果入湖联调

`diagnostics.agent_platform_lake` 用于第一阶段的单向联调：读取目录、调用一个公开的文本智能体、
保存完整调用记录、上传独立 Silver 表，再按会话 ID 和事件 ID 读回核对。
它记录的是一次外部智能体调用，未知的内部模型用量和费用保持空值；联调数据标记为不可训练，
不据此宣布 FancyClaw 七表发布完成。该工具不提供智能体反向查询数据湖的能力。

目录密钥通过环境变量 `CATALOG_KEY` 提供，只发送到目录接口。以下命令在 `brain/` 下执行：

```bash
python -m diagnostics.agent_platform_lake \
  --directory ../artifacts/agent-platform-call-01 \
  --agent-origin http://192.168.100.202:32670 \
  --agent-id f5b7de28-e072-4680-ab9b-fe4c671de2e3 \
  --account-id YOUR_ACCOUNT_ID \
  --message '请只回答：接口联调成功。' \
  --prefix tongyu_account \
  --lake-cookies /private/path/lake-cookies.json
```

每次 `run` 使用新目录；已有目录会在调用前拒绝，以免重复触发模型。
目录在请求前原子创建，`attempt.json` 保留会话标识；调用结果未知时先核对服务端会话状态，
不自动重发推理请求。
成功响应先保存为 `invocation.json` 和固定的 `staging-request.json`。
上传失败后，使用同一目录及 `--action upload` 重试，只上传，不再调用智能体。
`--action verify` 则只查询验证。`verification.json` 中 `all_fields_match: true`
才表示读回的完整内容、哈希、账号、智能体、会话及事件关联字段均一致；接收回执不能代替它。

通过 SSH 转发访问时，把 `--agent-origin` 指向本机转发端口，同时用
`--published-origin http://192.168.100.202:32670` 指定目录声明的源地址。
调用地址必须与这一已配置源地址及部署 ID 严格匹配，目录密钥不会转发到推理接口。
仅凭目录密钥不能调用需要额外鉴权且未公开调用地址的部署。

离线测试：`python -m unittest discover -s tests -p 'test_agent_platform_lake.py' -v`。

## 持续自动接入外部智能体

`tongyu_brain.agent_platform_sync` 在 Tongyu 网关的生命周期中运行持久化队列。
在 `/agent-platform` 使用现有 Tongyu 账号登录、选择已开放的智能体并提交问题后，
服务依次保存请求、调用智能体、保存脱敏结果、上传独立 Silver 表、读回核验完整内容。
页面分别展示调用状态和入湖状态，最近调用保留请求、会话、追踪与入湖事件编号。
这一入口不依赖操作人员执行导出脚本，也不依赖浏览器持续打开。
页面使用 Tongyu 账号登录。账号或密码错误会提示检查登录信息；会话真正失效时，
页面停止轮询并返回登录表单，同一账号重新登录后可继续查看原有调用记录。

首批部署范围为 202 的 `mengfei` 账号和“简单聊天流”，入口为
[Tongyu 外部智能体](http://192.168.100.202:18760/agent-platform)。
只有经由该入口或对应 `/api/agent-platform/calls` API 发起的外部调用进入此队列。
其他账号、原有 Tongyu 对话、平台自身页面发起的调用不由此队列采集；
原有 Tongyu 自动归档保持独立。其他智能体需要逐个核对请求契约后加入显式名单。

### 服务配置

在 `TONGYU_ACCOUNTS_DIR` 根目录放置 `external-agent-platform.json`，权限必须为 `0600`，
且不能是符号链接。配置中的账号 ID 来自现有 AccountRegistry；当前版本只接受一个显式账号。
以下是占位示例，真实密钥通过部署环境单独提供，不提交到仓库：

```json
{
  "enabled": true,
  "agent_origin": "http://agent-platform-host:32670",
  "catalog_key": "REPLACE_WITH_DIRECTORY_KEY",
  "lake_origin": "http://data-lake-host:31986",
  "lake_agent_token": "agt_REPLACE_WITH_SCOPED_TOKEN",
  "lake_query_key": "dlk_REPLACE_WITH_READ_ONLY_KEY",
  "accounts": {
    "00000000000000000000000000000000": {
      "prefix": "tongyu_account",
      "agents": ["f5b7de28-e072-4680-ab9b-fe4c671de2e3"]
    }
  }
}
```

上传令牌绑定 source `tongyu-agent-platform`，写入目标只开放
`silver.<prefix>_agent_calls_v1`，单批上限为 1 MiB。
查询使用另一枚仅具有 `dataset:read` scope 的 API Key。
两者只在服务端使用，目录密钥也不发送给调用接口或浏览器。
未配置时队列不会访问外部服务，未开放账号的调用 API 返回 403。

队列随现有 `tongyu-brain.service` 启动；服务必须使用单个 Uvicorn worker，
以保证只有一个调用与投递执行器。部署时先备份当前网关文件，按现有版本保留其他安装钩子，
增加 `install(app, db, auth)` 与 `install_gateway(app, registry)` 两处安装调用。
本次 202 部署沿用已启用开机启动的 systemd 服务，未改动原有归档配置。

### 重试、追溯和验收

每个请求携带客户端生成的 32 位十六进制 `request_id`。同账号、同编号和同输入返回已有记录；
同编号但输入不同返回 409。会话 ID 由账号与请求 ID 派生，账号不能通过请求体切换。
请求及投递状态保存在该账号已有 SQLite 数据库的独立 `external_agent_calls` 表中。

调用只执行一次。调用超时或重启造成的未知结果保留为 `unknown`，不会自动重新调用模型。
已保存的入湖事件内容和 ID 固定，网络失败只重试上传或查询；服务重启后继续处理未完成投递。
读回完整内容、哈希、账号、智能体、会话、追踪与事件编号均匹配后才标记 `verified`。
读回存在差异时标记 `blocked`，不会显示入湖核验成功。
服务停机后未完成的调用不会被重放，已排队但尚未调用的请求会继续执行。

验收时从页面发起一条真实调用，等待“调用成功 · 已入湖并核验”，再用页面中的事件编号查询：

```sql
SELECT event_id, account_id, agent_id, session_id, trace_id,
       payload_sha256, record_payload
FROM iceberg.silver.tongyu_mengfei_agent_calls_v1
WHERE event_id = 'REPLACE_WITH_EVENT_ID';
```

再次提交同一 `request_id` 应返回同一会话和事件；数据湖中应只有一行。
本链路保存调用级记录，内部模型用量与费用未知时仍为 NULL，记录不进入训练集；
它不自动生成新的 FancyClaw 七表批次，也不提供智能体反向读取数据湖的能力。

回归命令：`python -m unittest discover -s tests -p 'test_agent_platform*.py' -v`。
