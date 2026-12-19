# 示例数据

这组数据用于演示全部规则，日期固定为 2026-12-19 前后，方便复现报告。

## 文件

- `sample.ics`：6 个事件
  - “每日同步会”和“设计评审”共享参与者 Bob，时间重叠 15 分钟
  - “每日同步会”和“平台周会”共享团队单元 `platform`，时间重叠 10 分钟
  - “客户回访（未写时区）”没有 TZID（floating time），只提示需确认，不猜时区
  - “团队建设日”是全天事件（DATE），不参与时间重叠
  - “海外同事同步（UTC）”使用 UTC，报告会换算到显示时区并保留原始含义
- `sample_tasks.json`：覆盖逾期、临近截止、阻塞标记/标签、缺负责人、缺截止日期、未完成依赖、非法日期
- `sample_tasks.csv`：演示 CSV 导入（含逗号分隔的标签、分号分隔的依赖、`yes` 表示阻塞）

## 重新生成示例报告

在仓库根目录执行：

```bash
PYTHONPATH=src python3 -m daily_sync_risk \
  --config config.yaml \
  --calendar examples/sample.ics \
  --tasks examples/sample_tasks.json \
  --date 2026-12-19 \
  --format md --out examples/report.md

PYTHONPATH=src python3 -m daily_sync_risk \
  --config config.yaml \
  --calendar examples/sample.ics \
  --tasks examples/sample_tasks.json \
  --date 2026-12-19 \
  --format json --out examples/report.json

PYTHONPATH=src python3 -m daily_sync_risk \
  --config config.yaml \
  --calendar examples/sample.ics \
  --tasks examples/sample_tasks.json \
  --date 2026-12-19 \
  --format html --out examples/report.html
```

把 `--date` 改成别的日期可以观察逾期/临近截止规则的变化；去掉 `--date` 则使用当天日期。
