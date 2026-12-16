# Tongyu 账号数据转换与入湖

将已有 Tongyu Brain 账号 JSONL 导出（字段版本 1 或 2）转换为 FancyClaw
v2.3 的七表结构，生成账号隔离的 Spark SQL，并提供暂存上传和最终读回核验命令。
转换器不调用模型，不修改 Brain，也不启动训练或生成评测分数。

## 当前状态和边界

离线转换、暂存上传、去重重试和暂存内容读回已验证。当前数据湖的通用 `split`
组件只生成脚本；调度成功不代表实际写表，立即执行 SQL 的接口仅支持只读查询。
因此，**最终七表发布尚未验证完成**，需要维护人在具备写表权限的 Spark 环境中执行
生成的三个 SQL 脚本，再运行 `verify`。本 PR 的合并不能代替这一步。

`publish` 遇到服务器明确返回“全是空转桩”时会报错，并保存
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
