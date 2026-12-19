# Daily Sync Risk 报告 - 2026-12-19

> Daily Sync Risk 是本地运行的辅助工具：报告中的风险项表示“基于当前数据值得确认的情况”，不是对结果、进度或任何个人表现的确定性预测。请结合实际情况与相关人确认后再做决定。

## 基本信息

- 生成时间：2026-12-19T21:41:55+08:00
- 分析日期：2026-12-19
- 显示时区：Asia/Shanghai
- 隐私模式：standard

## 数据来源

- calendar：`examples/sample.ics`（6 条）
- tasks_json：`examples/sample_tasks.json`（7 条）

## 数据摘要

- 事件：共 6 个，其中 4 个具备可比较的时间与时区
- 任务：共 7 个；进入分析 7 个（未完成 6，已完成 1，状态未知 0），按标签排除 0 个
- 解析/数据问题：3 条

## 风险统计

- 风险总数：16
- 按级别：high 6 / medium 6 / low 4
- 规则命中：calendar_overlap 2、task_overdue 1、task_due_soon 2、task_blocked 2、task_missing_assignee 2、task_missing_due_date 2、task_unfinished_dependency 1、needs_confirmation 4

## 风险详情

### 1. [high] 日程重叠（calendar_overlap）

- 置信度：high
- 风险 ID：`calendar_overlap:18d0c64ae0`
- 涉及条目：`evt-daily-sync`、`evt-design-review`
- 原因：事件「每日同步会」与「设计评审」在时间上重叠 15 分钟（共同参与者：Bob <bob@example.com>），可能造成同一参与者或团队需要同时处理两件事。
- 证据：

```json
{
  "display_timezone": "Asia/Shanghai",
  "overlap_start_display": "2026-12-21T09:15+08:00",
  "overlap_end_display": "2026-12-21T09:30+08:00",
  "overlap_minutes": 15,
  "event_a": {
    "event_id": "evt-daily-sync",
    "title": "每日同步会",
    "start": {
      "raw": "20261221T090000",
      "kind": "zoned",
      "tzid": "Asia/Shanghai",
      "display": "2026-12-21T09:00+08:00"
    },
    "end": {
      "raw": "20261221T093000",
      "kind": "zoned",
      "tzid": "Asia/Shanghai",
      "display": "2026-12-21T09:30+08:00"
    },
    "participants": [
      "alice@example.com",
      "bob@example.com"
    ],
    "organizer": "alice@example.com",
    "team_units": [
      "platform"
    ],
    "source": "examples/sample.ics"
  },
  "event_b": {
    "event_id": "evt-design-review",
    "title": "设计评审",
    "start": {
      "raw": "20261221T091500",
      "kind": "zoned",
      "tzid": "Asia/Shanghai",
      "display": "2026-12-21T09:15+08:00"
    },
    "end": {
      "raw": "20261221T100000",
      "kind": "zoned",
      "tzid": "Asia/Shanghai",
      "display": "2026-12-21T10:00+08:00"
    },
    "participants": [
      "bob@example.com",
      "carol@example.com"
    ],
    "organizer": null,
    "team_units": [],
    "source": "examples/sample.ics"
  },
  "shared_participants": [
    "bob@example.com"
  ],
  "shared_team_units": [],
  "overlap_policy": "both",
  "time_note": "display 字段已换算到显示时区；raw/kind/tzid 保留原始时间写法与时区含义。"
}
```

- 建议：确认是否需要调整其中一个日程，或明确各自的实际出席人；如果时间可以错开，请更新日历。

### 2. [high] 日程重叠（calendar_overlap）

- 置信度：high
- 风险 ID：`calendar_overlap:da0e58b87b`
- 涉及条目：`evt-daily-sync`、`evt-platform-sync`
- 原因：事件「每日同步会」与「平台周会」在时间上重叠 10 分钟（共同团队单元：platform），可能造成同一参与者或团队需要同时处理两件事。
- 证据：

```json
{
  "display_timezone": "Asia/Shanghai",
  "overlap_start_display": "2026-12-21T09:20+08:00",
  "overlap_end_display": "2026-12-21T09:30+08:00",
  "overlap_minutes": 10,
  "event_a": {
    "event_id": "evt-daily-sync",
    "title": "每日同步会",
    "start": {
      "raw": "20261221T090000",
      "kind": "zoned",
      "tzid": "Asia/Shanghai",
      "display": "2026-12-21T09:00+08:00"
    },
    "end": {
      "raw": "20261221T093000",
      "kind": "zoned",
      "tzid": "Asia/Shanghai",
      "display": "2026-12-21T09:30+08:00"
    },
    "participants": [
      "alice@example.com",
      "bob@example.com"
    ],
    "organizer": "alice@example.com",
    "team_units": [
      "platform"
    ],
    "source": "examples/sample.ics"
  },
  "event_b": {
    "event_id": "evt-platform-sync",
    "title": "平台周会",
    "start": {
      "raw": "20261221T092000",
      "kind": "zoned",
      "tzid": "Asia/Shanghai",
      "display": "2026-12-21T09:20+08:00"
    },
    "end": {
      "raw": "20261221T095000",
      "kind": "zoned",
      "tzid": "Asia/Shanghai",
      "display": "2026-12-21T09:50+08:00"
    },
    "participants": [
      "dave@example.com"
    ],
    "organizer": null,
    "team_units": [
      "platform"
    ],
    "source": "examples/sample.ics"
  },
  "shared_participants": [],
  "shared_team_units": [
    "platform"
  ],
  "overlap_policy": "both",
  "time_note": "display 字段已换算到显示时区；raw/kind/tzid 保留原始时间写法与时区含义。"
}
```

- 建议：确认是否需要调整其中一个日程，或明确各自的实际出席人；如果时间可以错开，请更新日历。

### 3. [high] 任务逾期（task_overdue）

- 置信度：high
- 风险 ID：`task_overdue:db91ff2029`
- 涉及条目：`T-101`
- 原因：任务「上线检查清单」尚未完成（状态：in_progress），截止日期 2026-12-18 早于分析日期 2026-12-19，已逾期 1 天。
- 证据：

```json
{
  "task_id": "T-101",
  "title": "上线检查清单",
  "status": "in_progress",
  "assignee": "alice@example.com",
  "due_date": "2026-12-18",
  "due_date_raw": "2026-12-18",
  "blocked": true,
  "labels": [
    "release"
  ],
  "dependencies": [
    "T-102"
  ],
  "updated_at": "2026-12-18T16:20:00+08:00",
  "source_url": "https://example.com/tasks/T-101",
  "source": "examples/sample_tasks.json",
  "analysis_date": "2026-12-19",
  "overdue_days": 1
}
```

- 建议：确认任务当前进度与新的可行截止日期，并与相关人同步；若任务已不再需要，请更新状态。

### 4. [high] 阻塞项（task_blocked）

- 置信度：high
- 风险 ID：`task_blocked:699289e678`
- 涉及条目：`T-101`
- 原因：任务「上线检查清单」被标记为阻塞（blocked 标记为 true），在阻塞解除前可能无法继续推进。
- 证据：

```json
{
  "task_id": "T-101",
  "title": "上线检查清单",
  "status": "in_progress",
  "assignee": "alice@example.com",
  "due_date": "2026-12-18",
  "due_date_raw": "2026-12-18",
  "blocked": true,
  "labels": [
    "release"
  ],
  "dependencies": [
    "T-102"
  ],
  "updated_at": "2026-12-18T16:20:00+08:00",
  "source_url": "https://example.com/tasks/T-101",
  "source": "examples/sample_tasks.json",
  "blocked_labels": [],
  "configured_blocked_labels": [
    "blocked",
    "阻塞"
  ]
}
```

- 建议：确认阻塞原因、解除条件和跟进人，必要时更新任务状态与说明，让相关人及时了解。

### 5. [high] 阻塞项（task_blocked）

- 置信度：high
- 风险 ID：`task_blocked:9785958bba`
- 涉及条目：`T-104`
- 原因：任务「等待安全评审」被标记为阻塞（命中阻塞标签：blocked），在阻塞解除前可能无法继续推进。
- 证据：

```json
{
  "task_id": "T-104",
  "title": "等待安全评审",
  "status": "blocked",
  "assignee": "carol@example.com",
  "due_date": null,
  "due_date_raw": null,
  "blocked": false,
  "labels": [
    "blocked",
    "security"
  ],
  "dependencies": [],
  "updated_at": "2026-12-18T11:00:00+08:00",
  "source_url": "https://example.com/tasks/T-104",
  "source": "examples/sample_tasks.json",
  "blocked_labels": [
    "blocked"
  ],
  "configured_blocked_labels": [
    "blocked",
    "阻塞"
  ]
}
```

- 建议：确认阻塞原因、解除条件和跟进人，必要时更新任务状态与说明，让相关人及时了解。

### 6. [high] 未完成依赖（task_unfinished_dependency）

- 置信度：high
- 风险 ID：`task_unfinished_dependency:69fd8cd0cb`
- 涉及条目：`T-101`、`T-102`
- 原因：任务「上线检查清单」尚未完成，且它依赖的任务「数据库迁移脚本」（T-102）仍未完成（状态：open）。
- 证据：

```json
{
  "task": {
    "task_id": "T-101",
    "title": "上线检查清单",
    "status": "in_progress",
    "assignee": "alice@example.com",
    "due_date": "2026-12-18",
    "due_date_raw": "2026-12-18",
    "blocked": true,
    "labels": [
      "release"
    ],
    "dependencies": [
      "T-102"
    ],
    "updated_at": "2026-12-18T16:20:00+08:00",
    "source_url": "https://example.com/tasks/T-101",
    "source": "examples/sample_tasks.json"
  },
  "dependency": {
    "task_id": "T-102",
    "title": "数据库迁移脚本",
    "status": "open",
    "assignee": "bob@example.com",
    "due_date": "2026-12-20",
    "due_date_raw": "2026-12-20",
    "blocked": false,
    "labels": [
      "db"
    ],
    "dependencies": [],
    "updated_at": "2026-12-19T09:10:00+08:00",
    "source_url": "https://example.com/tasks/T-102",
    "source": "examples/sample_tasks.json"
  },
  "analysis_date": "2026-12-19"
}
```

- 建议：与依赖任务的负责人确认完成时间，评估是否需要调整顺序、拆分任务或提前沟通。

### 7. [medium] 截止日期临近（task_due_soon）

- 置信度：high
- 风险 ID：`task_due_soon:5091477238`
- 涉及条目：`T-102`
- 原因：任务「数据库迁移脚本」尚未完成（状态：open），将在 1 天后到期（截止日期 2026-12-20，警告窗口 3 天）。
- 证据：

```json
{
  "task_id": "T-102",
  "title": "数据库迁移脚本",
  "status": "open",
  "assignee": "bob@example.com",
  "due_date": "2026-12-20",
  "due_date_raw": "2026-12-20",
  "blocked": false,
  "labels": [
    "db"
  ],
  "dependencies": [],
  "updated_at": "2026-12-19T09:10:00+08:00",
  "source_url": "https://example.com/tasks/T-102",
  "source": "examples/sample_tasks.json",
  "analysis_date": "2026-12-19",
  "days_until_due": 1,
  "warning_days": 3
}
```

- 建议：确认剩余工作量和截止日期是否仍然可行；如有阻塞或风险，请尽早说明并调整计划。

### 8. [medium] 截止日期临近（task_due_soon）

- 置信度：high
- 风险 ID：`task_due_soon:919017b7b4`
- 涉及条目：`T-103`
- 原因：任务「补充监控面板」尚未完成（状态：todo），将在 2 天后到期（截止日期 2026-12-21，警告窗口 3 天）。
- 证据：

```json
{
  "task_id": "T-103",
  "title": "补充监控面板",
  "status": "todo",
  "assignee": null,
  "due_date": "2026-12-21",
  "due_date_raw": "2026-12-21",
  "blocked": false,
  "labels": [
    "observability"
  ],
  "dependencies": [
    "T-999"
  ],
  "updated_at": "2026-12-19T10:00:00+08:00",
  "source_url": null,
  "source": "examples/sample_tasks.json",
  "analysis_date": "2026-12-19",
  "days_until_due": 2,
  "warning_days": 3
}
```

- 建议：确认剩余工作量和截止日期是否仍然可行；如有阻塞或风险，请尽早说明并调整计划。

### 9. [medium] 缺少负责人（task_missing_assignee）

- 置信度：high
- 风险 ID：`task_missing_assignee:09c49e8b4c`
- 涉及条目：`T-103`
- 原因：任务「补充监控面板」尚未完成，但缺少负责人（assignee 为空或未提供）。
- 证据：

```json
{
  "task_id": "T-103",
  "title": "补充监控面板",
  "status": "todo",
  "assignee": null,
  "due_date": "2026-12-21",
  "due_date_raw": "2026-12-21",
  "blocked": false,
  "labels": [
    "observability"
  ],
  "dependencies": [
    "T-999"
  ],
  "updated_at": "2026-12-19T10:00:00+08:00",
  "source_url": null,
  "source": "examples/sample_tasks.json",
  "analysis_date": "2026-12-19"
}
```

- 建议：为该任务指定负责人；如果确实暂不需要负责人，请在任务说明中写清楚。

### 10. [medium] 缺少负责人（task_missing_assignee）

- 置信度：high
- 风险 ID：`task_missing_assignee:42e1d1e797`
- 涉及条目：`T-106`
- 原因：任务「接口联调」尚未完成，但缺少负责人（assignee 为空或未提供）。
- 证据：

```json
{
  "task_id": "T-106",
  "title": "接口联调",
  "status": "open",
  "assignee": null,
  "due_date": null,
  "due_date_raw": null,
  "blocked": false,
  "labels": [
    "api"
  ],
  "dependencies": [],
  "updated_at": "2026-12-17T14:30:00+08:00",
  "source_url": null,
  "source": "examples/sample_tasks.json",
  "analysis_date": "2026-12-19"
}
```

- 建议：为该任务指定负责人；如果确实暂不需要负责人，请在任务说明中写清楚。

### 11. [medium] 缺少截止日期（task_missing_due_date）

- 置信度：high
- 风险 ID：`task_missing_due_date:4d70369d37`
- 涉及条目：`T-106`
- 原因：任务「接口联调」尚未完成，但没有截止日期（due_date 为空或未提供）。
- 证据：

```json
{
  "task_id": "T-106",
  "title": "接口联调",
  "status": "open",
  "assignee": null,
  "due_date": null,
  "due_date_raw": null,
  "blocked": false,
  "labels": [
    "api"
  ],
  "dependencies": [],
  "updated_at": "2026-12-17T14:30:00+08:00",
  "source_url": null,
  "source": "examples/sample_tasks.json",
  "analysis_date": "2026-12-19"
}
```

- 建议：补充截止日期；如果确实没有截止日期，请说明原因或目标时间范围。

### 12. [medium] 缺少截止日期（task_missing_due_date）

- 置信度：high
- 风险 ID：`task_missing_due_date:ee75f7390f`
- 涉及条目：`T-104`
- 原因：任务「等待安全评审」尚未完成，但没有截止日期（due_date 为空或未提供）。
- 证据：

```json
{
  "task_id": "T-104",
  "title": "等待安全评审",
  "status": "blocked",
  "assignee": "carol@example.com",
  "due_date": null,
  "due_date_raw": null,
  "blocked": false,
  "labels": [
    "blocked",
    "security"
  ],
  "dependencies": [],
  "updated_at": "2026-12-18T11:00:00+08:00",
  "source_url": "https://example.com/tasks/T-104",
  "source": "examples/sample_tasks.json",
  "analysis_date": "2026-12-19"
}
```

- 建议：补充截止日期；如果确实没有截止日期，请说明原因或目标时间范围。

### 13. [low] 数据不足需确认（needs_confirmation）

- 置信度：low
- 风险 ID：`needs_confirmation:30eac19a40`
- 涉及条目：`evt-floating`
- 原因：事件时间未指定时区（floating time），无法可靠换算，需确认。
- 证据：

```json
{
  "source": "examples/sample.ics",
  "item": "evt-floating",
  "field": "DTSTART",
  "message": "事件时间未指定时区（floating time），无法可靠换算，需确认。"
}
```

- 建议：补充或核对该字段后重新运行分析；在此之前，不要把相关结论当作最终判断。

### 14. [low] 数据不足需确认（needs_confirmation）

- 置信度：low
- 风险 ID：`needs_confirmation:57ff26abc4`
- 涉及条目：`evt-all-day`
- 原因：全天事件（仅日期）没有具体时间，未参与日程冲突检查。需确认。
- 证据：

```json
{
  "source": "examples/sample.ics",
  "item": "evt-all-day",
  "field": "DTSTART",
  "message": "全天事件（仅日期）没有具体时间，未参与日程冲突检查。需确认。"
}
```

- 建议：补充或核对该字段后重新运行分析；在此之前，不要把相关结论当作最终判断。

### 15. [low] 数据不足需确认（needs_confirmation）

- 置信度：low
- 风险 ID：`needs_confirmation:6f100194cd`
- 涉及条目：`T-103`、`T-999`
- 原因：任务「补充监控面板」依赖的任务「T-999」不在已导入的数据中，无法确认其是否完成。需确认。
- 证据：

```json
{
  "task": {
    "task_id": "T-103",
    "title": "补充监控面板",
    "status": "todo",
    "source": "examples/sample_tasks.json",
    "due_date": "2026-12-21",
    "due_date_raw": "2026-12-21"
  },
  "missing_dependency": "T-999",
  "field": "dependencies"
}
```

- 建议：补充或核对该字段后重新运行分析；在此之前，不要把相关结论当作最终判断。

### 16. [low] 数据不足需确认（needs_confirmation）

- 置信度：low
- 风险 ID：`needs_confirmation:f4c2354666`
- 涉及条目：`T-107`
- 原因：无法解析截止日期「TBD」，未参与逾期/临近判断。需确认。
- 证据：

```json
{
  "source": "examples/sample_tasks.json",
  "item": "T-107",
  "field": "due_date",
  "message": "无法解析截止日期「TBD」，未参与逾期/临近判断。需确认。"
}
```

- 建议：补充或核对该字段后重新运行分析；在此之前，不要把相关结论当作最终判断。

## 未分析或无法解析的数据

- `evt-floating`（字段 `DTSTART`）：事件时间未指定时区（floating time），无法可靠换算，需确认。（来源：examples/sample.ics）
- `evt-all-day`（字段 `DTSTART`）：全天事件（仅日期）没有具体时间，未参与日程冲突检查。需确认。（来源：examples/sample.ics）
- `T-107`（字段 `due_date`）：无法解析截止日期「TBD」，未参与逾期/临近判断。需确认。（来源：examples/sample_tasks.json）

## 数据充分性提示

- 有 4 项数据不足或无法可靠解析，已标记为“需确认”，相关结论可能不完整。

## 隐私说明

本工具默认只在本地读取你提供的文件；只有显式提供 --github-repo 时才会调用 GitHub 只读 API。当前隐私模式为 standard：报告会保留参与者、负责人、任务/事件标题、描述和来源链接等原始信息，分享前请自行评估是否需要脱敏。

## 免责声明

Daily Sync Risk 是本地运行的辅助工具：报告中的风险项表示“基于当前数据值得确认的情况”，不是对结果、进度或任何个人表现的确定性预测。请结合实际情况与相关人确认后再做决定。
