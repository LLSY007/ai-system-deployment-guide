# 接口契约 armada.review-queue/1

输入：CLI 唯一参数为本地普通文件路径，大小 ≤1 MiB，严格 UTF-8（接受 BOM、LF、CRLF），不接收 NUL。只读不改写。**仅面向遵守模板的审查摘要，不是通用 Markdown 评分器**。默认读取 Markdown-it CommonMark 模式块结构。按一级至六级标题检查向下跳级；三个具名主区只识别文档根的二级标题。HTML和代码不以正则假装 Markdown 标题。

输出：stdout 为单个 UTF-8 JSON 对象。contract、status、原始输入的 sha256、sections（首个具名区标题的行号）、queue（定位条目）、findings（结构警告和行号，全文问题用 null）、semantics_verified=false、release_authorized=false。queue 项仅带 state/line/source_ids（字符串数组）；无原文、路径、主机名和当前时间戳。顺序固定为 conflict → gap → decision → inference → claimed_checked，每种按原文行号。declared_clear 不进入队列。source_ids 只是文内指针；工具不验证 URI、来源可信度、结论正确性、完整性或审批权限。

| 退出码 | 状态 | 宿主下一步 |
| --- | --- | --- |
| 0 | READY_FOR_READER | 排给读者，不得据此签收 |
| 1 | HUMAN_REVIEW | 结构就绪且存在公开声明的未决项；优先按 queue 复核 |
| 1 | FIX_STRUCTURE | findings 非空；先显示具体位置，不隐藏已有未决项 |
| 2 | 无报告 | 读取/依赖/参数/编码错误：stdout 为空，stderr 单行 JSON error；不重试付费流程 |

可定位样例：完整模板、缺口/冲突/决策、缺标题和来源编号，分别见 examples。系统调用建议使用“node 可执行文件 + 参数数组”，不要把文档内容或路径拼成命令。文档夹有其他样式的叙述、引用、表格、图像或脚注可能不进入队列；unknown/未识别格式不代表没有风险。人工编辑期间的并发快照由宿主管理，可以用原始字节 SHA 检查回执是否已过期。

另提供跨平台 Node 本地宿主适配器 `host.cjs`：调用同一 CLI，将 JSON 转为中文复核卡。默认返回行号、标签和来源编号；显式 `--local-preview` 时，比对原始字节 SHA 后回显文件中最多 100 字符/条的局部文字。预览最多显示前 8 项结构提醒和 8 个队列条目；JSON 入口不裁剪。适配器不写文件，不代表实际安装于特定商业宿主。
