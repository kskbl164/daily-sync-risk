"""命令行入口：daily-sync-risk [选项]。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .config import PRIVACY_MODES, load_config, validate_config
from .errors import DailySyncError, InputError
from .pipeline import Inputs, run_analysis
from .reporters import render_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="daily-sync-risk",
        description=(
            "本地优先的每日协作风险整理工具：导入日历、任务和只读 GitHub Issues，"
            "生成可解释的 Markdown/JSON/HTML 报告。结果只是辅助线索，不是预测。"
        ),
    )
    parser.add_argument("--config", metavar="FILE", help="YAML 配置文件路径（缺省使用内置默认值）")
    parser.add_argument(
        "--calendar",
        action="append",
        default=[],
        metavar="FILE",
        help="导入 .ics 日历文件，可重复指定",
    )
    parser.add_argument(
        "--tasks",
        action="append",
        default=[],
        metavar="FILE",
        help="导入任务文件（.json 或 .csv），可重复指定",
    )
    parser.add_argument(
        "--github-repo",
        metavar="OWNER/REPO",
        help="只读导入 GitHub Issues（公开仓库可不设令牌；私有仓库设置 GITHUB_TOKEN）",
    )
    parser.add_argument(
        "--github-limit",
        type=int,
        default=100,
        metavar="N",
        help="GitHub Issues 最多导入数量（默认 100）",
    )
    parser.add_argument(
        "--date",
        dest="analysis_date",
        metavar="YYYY-MM-DD",
        help="分析日期（默认使用配置或系统日期）",
    )
    parser.add_argument("--timezone", metavar="TZ", help="显示时区（IANA 名称，如 Asia/Shanghai）")
    parser.add_argument(
        "--warning-days",
        type=int,
        metavar="N",
        help="截止日期临近的警告天数",
    )
    parser.add_argument(
        "--privacy",
        choices=PRIVACY_MODES,
        help="隐私模式：standard 或 redacted",
    )
    parser.add_argument(
        "--format",
        choices=("md", "json", "html"),
        default="md",
        help="输出格式（默认 md）",
    )
    parser.add_argument("--out", metavar="FILE", help="输出文件路径（缺省打印到标准输出）")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _default_demo_inputs() -> tuple[list[str], list[str]] | None:
    examples_dir = Path("examples")
    calendar = examples_dir / "sample.ics"
    tasks = examples_dir / "sample_tasks.json"
    if calendar.is_file() and tasks.is_file():
        return [str(calendar)], [str(tasks)]
    return None


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        base_config = load_config(args.config)
        overrides: dict[str, object] = {}
        if args.analysis_date is not None:
            overrides["analysis_date"] = args.analysis_date
        if args.timezone is not None:
            overrides["timezone"] = args.timezone
        if args.warning_days is not None:
            overrides["warning_days"] = args.warning_days
        if args.privacy is not None:
            overrides["privacy"] = args.privacy
        config = validate_config(overrides, base=base_config) if overrides else base_config

        if not (1 <= args.github_limit <= 1000):
            raise InputError("--github-limit 必须在 1–1000 之间")

        calendar_paths = list(args.calendar)
        task_paths = list(args.tasks)
        if not calendar_paths and not task_paths and not args.github_repo:
            demo = _default_demo_inputs()
            if demo is None:
                raise InputError(
                    "未指定任何输入。请使用 --calendar / --tasks / --github-repo，"
                    "或在包含 examples/ 的仓库根目录运行演示模式。"
                )
            calendar_paths, task_paths = demo
            print("未指定输入，使用 examples/ 示例数据（演示模式）。", file=sys.stderr)

        report = run_analysis(
            config,
            Inputs(
                calendar_paths=tuple(calendar_paths),
                task_paths=tuple(task_paths),
                github_repo=args.github_repo,
                github_limit=args.github_limit,
            ),
        )
        output = render_report(report, args.format)

        if args.out:
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(output, encoding="utf-8")
            print(f"报告已写入 {out_path}", file=sys.stderr)
        else:
            sys.stdout.write(output)
        return 0
    except DailySyncError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
