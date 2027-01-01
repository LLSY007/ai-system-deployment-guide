# M04-P01 输入/输出契约（v0.1.3）

- `contract_version`: `M04-P01-1.2.0`
- `semantic_label`: 恒为 `null`（只做确定性结构校验，不判断语义）

## 1. CLI

```
m04-snapshot.mjs --input <file.md> --store <dir>
```

仅接受这两个参数（各一次，顺序不限）；缺失/多余/未知参数 → exit 2。

## 2. 输入文件契约

- UTF-8；首行 `---` 开启 YAML Frontmatter，随后某行 `---` 闭合；其后全部字节为正文。
- 首行 `---js` 等可执行标记 → 拒绝（`executable_frontmatter`）。
- Frontmatter 必须是 mapping；只允许 core 类型；禁止 anchors/aliases、非 core 标签、重复键。
- 必填：`prompt_id`（`^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$`）、`prompt_version`（`x.y.z`）、`model`（非空字符串）。
- 可选：`model_profile`（`standard`|`reasoning`，默认 `standard`）、`params`/`parameters`（mapping）。
- 正文原始字节不重排；CRLF 仅报告（`R-FMT-01`），不改写。

## 3. 输出（成功：exit 0/1，stdout JSON）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `contract_version` | string | `M04-P01-1.2.0` |
| `status` | string | `OK` |
| `idempotent` | bool | 同身份同内容重放为 `true` |
| `prompt_id` / `prompt_version` / `model` / `model_profile` | string | 身份 |
| `hashes.prompt_sha256` | string | `sha256(canonical_json(metadata) + "\0" + body_sha256)` |
| `hashes.raw_sha256` | string | 输入原始字节 SHA-256 |
| `hashes.git_blob_sha1` | string | 与 `git hash-object` 等价 |
| `hashes.body_sha256` | string | 正文原始字节 SHA-256 |
| `issues[]` | array | `{rule_id,severity,line,column,evidence,message}`，按 line/column/rule_id 排序；evidence 为固定占位、message 为固定文案，不含输入派生字符串 |
| `summary` | object | `{total,errors,warnings,unknown}`，`unknown` 恒 0 |
| `input_sha256_before` / `input_sha256_after` | string | 运行前后输入哈希（必须相等） |
| `semantic_label` | null | 恒为 null |

### 规则集

- error：`R-FMT-01`、`R-SEC-02`、`R-SEC-03`、`R-TPL-01`、`R-MDL-01`、`R-CFG-01`
- warning：`R-CACHE-01`

### 退出码

- `0`：保存/幂等成功，error=0（可有 warning）
- `1`：保存/幂等成功，存在非安全类 error>0（exit 0 ≠ 全部通过）
- `2`：用法/输入/路径/存储拒绝，或安全命中（`security_rejected`，不写 store）；stdout 为空，stderr 单行 JSON

### 拒绝（stderr JSON）

`{contract_version, status:"REJECTED", reason, message, issues?, summary?, semantic_label:null}`

`reason` 枚举：`usage`、`input_missing`、`input_invalid`、`store_invalid`、`invalid_utf8`、`metadata_missing`、`executable_frontmatter`、`metadata_invalid`、`identity_invalid`、`security_rejected`、`path_alias`、`version_conflict`、`store_corrupt`、`store_locked`、`input_mutated`、`io_error`。

## 4. 存储契约（不可变）

```
store/blobs/<raw_sha256>.bin
store/records/<prompt_sha256>.json
store/refs/<prompt_id>/<prompt_version>.json
```

- blob 按内容寻址，逐字节保存输入。
- record 为确定性 JSON（无时间戳、无绝对路径）。
- ref 记录身份 → `contract_version` + `prompt_id` + `prompt_version` + `raw_sha256` + `prompt_sha256` + `git_blob_sha1` + `body_sha256` + model/profile。
- 幂等核对使用完整预期 ref 对象：核心身份不同 → `version_conflict`；核心相同但其他字段不符 → `store_corrupt`；再校验 record 与 blob，任一缺件/篡改 → `store_corrupt`（exit 2）。
- 同身份任一双哈希不同（含仅 raw 字节差异）→ `version_conflict`（exit 2），不覆盖。
- 写入：临时文件 `wx`(0600) → `linkSync` 排他发布 → 删除临时文件；ref 并发发布失败时重读判定。
- store 根 0700、文件 0600；`store/.lock` 为原子发布的单文件锁（`{pid, nonce}`，临时文件 `wx` → `linkSync`）：缺 owner/不可识别/死 PID 残留/他人持有 → `store_locked` fail closed 且不自动删除；释放仅移除自身 nonce 匹配的锁。
- store 路径或子路径含符号链接组件、输入位于 store 内、目标与输入同 inode → `path_alias`（exit 2）。
- 安全命中（R-SEC-02/03）→ `security_rejected`（exit 2），不创建 store、不写任何文件，证据恒为 `[REDACTED]`。

## 5. 明确不做的

- 不运行提示词、不调用模型/API、不联网、不付费、不执行 Frontmatter/模板。
- 不自动修改/重排/回滚输入；不覆盖已有快照；不自动升级 warning 为 error。
- 不做语义判断（BLUF、加粗、事实支持、可读性等）。
- 不声称全事务：锁为进程级锁文件，崩溃后残留锁需人工确认移除，极端情况可能留下临时文件，不影响已有快照。
- `R-SEC-02/03` 为启发式模式扫描，不是完整秘密检测。

## v0.1.3 补丁边界

仅修 IO 异常与测试标签；持久化契约 M04-P01-1.2.0 不变，历史 blob/record/ref 不迁移不覆盖。IO 异常以 exit 2、stdout 空、stderr 单行固定 JSON（io_error 或既有拒绝原因）报告，不输出异常堆栈和路径。临时文件仅清理本调用成功独占创建的文件；若清理本身被拒绝，停止并报告，不冒险删除他人文件。非全事务：失败可留下安全的内容寻址孤儿，或已完整发布的 ref（应核验）；不回滚既有数据。
