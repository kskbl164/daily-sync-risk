# Daily Sync Risk

本地优先的每日协作风险整理 MVP：导入团队日历（`.ics`）与任务（JSON / CSV / 只读 GitHub Issues），用可解释的规则找出**值得确认的协作风险**，输出 Markdown、JSON 或 HTML 报告。

> 它是辅助工具：报告列出的是“可能需要关注或确认的情况”，不是对结果、进度或任何个人表现的预测，也不会修改你的日历或任务数据。

## 能发现什么

| 规则（`rule`） | 默认 `severity` | 说明 |
| --- | --- | --- |
| `calendar_overlap` | high | 同一参与者或同一团队单元的有效事件在时间上重叠。无时区、未知时区、全天和未展开的重复事件不参与比较，会转为“需确认”。 |
| `task_overdue` | high | 未完成任务的截止日期早于分析日期。 |
| `task_due_soon` | medium | 未完成任务在 `warning_days` 窗口内到期（含分析当天）。 |
| `task_blocked` | high | 任务 `blocked` 标记为 true，或带有配置的阻塞标签。 |
| `task_missing_assignee` | medium | 未完成任务没有负责人。 |
| `task_missing_due_date` | medium | 未完成任务没有截止日期（“有原始值但无法解析”不算缺失，会走 `needs_confirmation`）。 |
| `task_unfinished_dependency` | high | 未完成任务依赖的任务仍然未完成。 |
| `needs_confirmation` | low | 关键字段缺失/无法解析、时间或状态无法可靠判断、依赖找不到等；`confidence` 固定为 low。 |

每条风险固定包含：

```json
{
  "id": "task_overdue:…",
  "rule": "task_overdue",
  "severity": "high | medium | low",
  "affected_items": ["T-101"],
  "reason": "…",
  "evidence": { "…": "原始字段、日期、时间与时区含义" },
  "recommendation": "…",
  "confidence": "high | medium | low"
}
```

风险 ID 根据规则、涉及条目和证据内容确定性地生成，同一份数据重复运行结果一致。

## 快速开始

需要 Python 3.12+，唯一运行依赖是 PyYAML。

```bash
cd daily-sync-risk
python3 -m venv .venv && . .venv/bin/activate   # 可选
pip install -e ".[dev]"

# 在仓库根目录运行演示模式：自动使用 examples/ 数据，输出 Markdown 到终端
daily-sync-risk --config config.yaml --date 2026-12-19

# JSON / HTML 与写文件
daily-sync-risk --format json --out report.json
daily-sync-risk --calendar examples/sample.ics --tasks examples/sample_tasks.csv --format html --out report.html
```

如果不方便安装，也可以在仓库根目录直接运行：

```bash
PYTHONPATH=src python3 -m daily_sync_risk --date 2026-12-19
```

演示数据覆盖了全部规则，生成好的三种格式报告在：

- [examples/report.md](examples/report.md)
- [examples/report.json](examples/report.json)
- [examples/report.html](examples/report.html)

## 命令行

```text
daily-sync-risk [--config FILE]
                [--calendar FILE]... [--tasks FILE]...
                [--github-repo OWNER/REPO] [--github-limit N]
                [--date YYYY-MM-DD] [--timezone TZ]
                [--warning-days N] [--privacy standard|redacted]
                [--format md|json|html] [--out FILE]
```

| 选项 | 作用 |
| --- | --- |
| `--config FILE` | YAML 配置；省略时使用内置默认值 |
| `--calendar FILE` | 导入 `.ics`，可重复指定 |
| `--tasks FILE` | 导入 `.json` 或 `.csv` 任务文件，可重复指定 |
| `--github-repo OWNER/REPO` | 只读导入 GitHub Issues；不设置时不会访问网络 |
| `--github-limit N` | GitHub Issues 最多导入数量，默认 100，范围 1–1000 |
| `--date YYYY-MM-DD` | 分析日期；覆盖配置；都未指定时使用系统日期（按显示时区计算） |
| `--timezone TZ` | 显示与计算时区（IANA 名称），覆盖配置 |
| `--warning-days N` | 截止日期临近警告窗口，覆盖配置 |
| `--privacy MODE` | `standard` 或 `redacted` |
| `--format FMT` | `md`（默认）、`json`、`html` |
| `--out FILE` | 输出文件；省略时写到标准输出 |

退出码：`0` 成功；`2` 配置/输入/网络等可预期错误（错误信息写到 stderr）。即使发现风险，退出码仍为 `0`——是否阻断流程由你决定。

没有任何输入参数时，如果在仓库根目录能找到 `examples/sample.ics` 和 `examples/sample_tasks.json`，会以演示模式运行（stderr 会提示）。

## 数据输入

### 日历 `.ics`

支持同一文件内的多个 `VEVENT`，会解析：

- `UID`、`SUMMARY`、`DTSTART`、`DTEND`、`DURATION`
- `DTSTART;TZID=…`（通过 `zoneinfo` 识别）、UTC（以 `Z` 结尾）
- `ATTENDEE`（邮箱归一化为小写，保留 `CN` 显示名）与 `ORGANIZER`
- `DESCRIPTION`（处理 RFC 5545 的转义与折行）
- 团队单元：`X-TEAM:platform` 或 `CATEGORIES:team:platform`（大小写不敏感）

不做猜测的部分：

- **没有 TZID 也没有 `Z`**：记为 `floating`，报告里明确提示“未指定时区”，**不参与重叠判断**。
- **TZID 无法识别**：记为 `unknown_tz`，同样跳过并提示。
- **仅日期事件（`VALUE=DATE`）**：记为全天事件，跳过时间重叠，并在“需确认”里说明。
- **`RRULE` / `RDATE`**：不展开重复实例，跳过重叠判断并提示。
- `VALARM` 等子组件被忽略；解析不了的行会列在“未分析或无法解析的数据”里。
- 没有 `DTEND`/`DURATION` 时遵循 RFC 5545 默认：DATE-TIME 事件与开始同时结束，全天事件持续一天。
- 重叠判断使用严格重叠（首尾相接不算重叠）；重叠证据里同时保留 `raw`（原始写法）、`kind`、`tzid` 和换算到显示时区的 `display` 时间。

### 任务 JSON / CSV

字段（都可选，但缺失会被报告或标记为“需确认”）：

| 字段 | 说明 |
| --- | --- |
| `id` | 任务编号；缺失时用位置标识 `task:row-N` 代替并标记需确认 |
| `title` | 标题 |
| `assignee` | 负责人（字符串） |
| `status` | 状态；`done` / `closed` / `completed` / `resolved` / `cancelled` / `canceled` / `wontfix` 视为关闭，其余非空值视为未完成；空值 → 需确认 |
| `due_date` | `YYYY-MM-DD`（兼容 ISO 日期时间，取日期部分）；无法解析时保留原文并标记需确认 |
| `blocked` | 布尔值，或 `true/false/yes/no/1/0/是/否` |
| `dependencies` | 依赖的任务 id 列表；字符串中用 `,` 或 `;` 分隔 |
| `labels` | 标签列表；字符串中用 `,` 或 `;` 分隔 |
| `updated_at` | ISO 时间，仅作信息保留 |
| `source_url` | 来源链接 |

JSON 可以是任务数组，也可以是 `{"tasks": [...]}`。CSV 首行为表头；空行会跳过。示例见 [examples/sample_tasks.json](examples/sample_tasks.json) 与 [examples/sample_tasks.csv](examples/sample_tasks.csv)。

### GitHub Issues（只读）

```bash
export GITHUB_TOKEN=…        # 可选；私有仓库或遇到限流时需要
daily-sync-risk --github-repo owner/repo --format json
```

- 只发送 **GET** 请求：`/repos/{owner}/{repo}/issues`（分页读取，跳过 Pull Request）以及每个 Issue 的 `/dependencies/blocked_by`。
- 令牌只从环境变量 `GITHUB_TOKEN` 读取，不通过命令行参数传递，也不会写入日志或报告。
- 只保留分析所需字段：`number`、`title`、`state`、`assignees`（多个时取第一位并提示需确认）、`labels`、`updated_at`、`html_url`、依赖 Issue 的编号。
- GitHub Issue 没有“截止日期”字段，因此不会编造：`due_date` 为空，会如实触发 `task_missing_due_date`（不是从里程碑或正文猜测出来的日期）。
- 依赖接口不可用/返回错误时，不中断主流程，而是为该 Issue 生成 `needs_confirmation`。

## 配置

示例见 [config.yaml](config.yaml)。配置可校验，未知键会报错；所有键都有默认值：

| 键 | 默认值 | 取值 |
| --- | --- | --- |
| `timezone` | `UTC` | 任意可识别的 IANA 时区，如 `Asia/Shanghai` |
| `analysis_date` | `null` | `YYYY-MM-DD` 或 `null`（使用系统日期，按 `timezone` 计算） |
| `warning_days` | `3` | 0–365 的整数 |
| `overlap_policy` | `both` | `both`（参与者或团队）/ `participant` / `team` |
| `severity_overrides` | `{}` | `规则名: high|medium|low`；规则名见上表 |
| `excluded_labels` | `[]` | 带这些标签的任务整体跳过分析（大小写不敏感） |
| `privacy` | `standard` | `standard` / `redacted` |
| `blocked_labels` | `[blocked, 阻塞]` | 视为阻塞标签的列表（大小写不敏感） |

被 `excluded_labels` 排除的任务不会参与规则判断，排除数量与 id 会写入报告的备注（JSON 中为 `notes`）。

## 报告

```bash
daily-sync-risk --format md    --out report.md
daily-sync-risk --format json  --out report.json
daily-sync-risk --format html  --out report.html
```

所有格式都包含：

- 生成时间、分析日期、显示时区、隐私模式
- 数据来源与输入摘要（文件路径 / GitHub 仓库、条目数量）
- 数据摘要与风险统计（按级别、按规则）
- 风险详情：规则、严重级别、置信度、涉及条目、原因、证据、建议
- 未分析或无法解析的数据
- 数据不足 / 无风险时的明确提示
- 隐私说明与免责声明（不出现“必定”“表现不佳”“预测某人不会完成”这类表述）

JSON 顶层结构：

```text
schema_version, generated_at, analysis_date, timezone,
privacy { mode, note }, sources[], summary{}, risks[],
unanalyzed[], notes[], disclaimer
```

## 隐私与数据边界

- 默认只在本地读取你显式传入的文件，不发起任何网络请求；只有传入 `--github-repo` 才访问 GitHub 只读 API。
- `privacy: standard` 会保留原始姓名、邮箱、任务/事件标题、描述和来源链接；分享报告前请自行判断是否需要脱敏。
- `privacy: redacted` 会把姓名、邮箱、标题、描述、团队名和链接替换为稳定占位符（例如 `<人员-1>`、`<标题-2>`），同一原文在所有位置使用同一占位符，风险结构与统计保持不变。
- 工具不会写回日历或任务，也不会修改 GitHub 上的任何内容。

## 开发与测试

```bash
pip install -e ".[dev]"
python -m pytest
```

测试覆盖：

- `tests/test_calendar.py`：事件字段、时区/浮动/全天/重复/未知时区、DURATION、折行与错误输入
- `tests/test_tasks.py`：JSON/CSV 导入、缺失字段、无法解析的日期、blocked 解析
- `tests/test_rules.py`：每条规则的正反例、重叠语义（参与者/团队/AND-OR 等价物）、严重级别覆盖、风险字段与确定性 ID
- `tests/test_reporters.py`：三种报告的内容、JSON 机器可读性、HTML 转义、无风险提示、redacted 脱敏
- `tests/test_config.py`：默认值、YAML 加载与各类校验错误
- `tests/test_github.py`：本地 mock HTTP 服务验证只读 GET、令牌头、分页数据映射与依赖失败处理
- `tests/test_cli.py`：命令行参数、输出文件、错误退出码与演示模式

## 项目结构

```text
src/daily_sync_risk/
  cli.py          命令行入口
  config.py       配置加载与校验
  models.py       领域模型（事件、任务、风险、报告）
  calendar.py     .ics 解析
  tasks.py        JSON / CSV 任务导入
  github.py       GitHub Issues 只读接入
  rules/          规则模块与注册表
    base.py
    calendar_rules.py
    task_rules.py
    data_rules.py
  reporters/      Markdown / JSON / HTML 报告
  privacy.py      隐私模式与脱敏
  pipeline.py     导入 → 过滤 → 规则 → 报告数据
tests/
  fixtures/       测试用 .ics
  test_*.py       单元测试
examples/
  sample.ics
  sample_tasks.json
  sample_tasks.csv
  report.md / report.json / report.html
  README.md
config.yaml
pyproject.toml
```

## 已知限制

- 不展开重复事件（`RRULE` / `RDATE`），只报告“需确认”。
- 浮动时间和全天事件无法参与精确的时间重叠判断，只标记需确认。
- 只做两两事件重叠检测，不计算会议室/设备等资源冲突，也不做最优排期。
- GitHub Issues 没有截止日期，导入时不会生成 due_date；需要截止日期请使用 JSON/CSV 任务，或把 Issue 的状态同步到任务文件。
- 分析日期按显示时区的“日历日”比较日期字段；若你的 `due_date` 有其他时区含义，请先统一到对应日期。
- 这是启发式规则整理工具：任何风险结论都需要结合实际情况人工确认，不构成对个人或项目结果的预测。
