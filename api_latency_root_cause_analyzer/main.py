#!/usr/bin/env python3
import argparse
import sys
from datetime import datetime
from typing import List

from log_parser import LogParser
from stats_analyzer import StatsAnalyzer
from root_cause_analyzer import RootCauseAnalyzer
from markdown_reporter import MarkdownReporter
from json_reporter import JsonReporter
from models import ApiLog, AnalysisReport


def parse_args():
    parser = argparse.ArgumentParser(
        description='API 延迟根因分析工具 - 分析接口访问日志，生成性能报告和根因分析'
    )
    
    parser.add_argument(
        'input_file',
        help='输入的 JSON 日志文件路径'
    )
    
    parser.add_argument(
        '-o', '--output',
        default='report',
        help='输出报告的基础名称 (默认: report)'
    )
    
    parser.add_argument(
        '-t', '--slow-threshold',
        type=float,
        default=1.0,
        help='慢接口响应时间阈值 (秒, 默认: 1.0)'
    )
    
    parser.add_argument(
        '--db-threshold',
        type=float,
        default=0.5,
        help='数据库慢查询阈值 (秒, 默认: 0.5)'
    )
    
    parser.add_argument(
        '--cache-threshold',
        type=float,
        default=0.7,
        help='缓存未命中率阈值 (默认: 0.7, 即 70% 未命中)'
    )
    
    parser.add_argument(
        '--upstream-threshold',
        type=float,
        default=0.3,
        help='上游服务慢调用阈值 (秒, 默认: 0.3)'
    )
    
    parser.add_argument(
        '--json-only',
        action='store_true',
        help='只生成 JSON 报告'
    )
    
    parser.add_argument(
        '--markdown-only',
        action='store_true',
        help='只生成 Markdown 报告'
    )
    
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='显示详细输出'
    )
    
    return parser.parse_args()


def analyze_logs(logs: List[ApiLog], args) -> AnalysisReport:
    if not logs:
        raise ValueError("没有有效的日志数据")
    
    timestamps = [log.timestamp for log in logs]
    time_range_start = min(timestamps)
    time_range_end = max(timestamps)
    
    stats_analyzer = StatsAnalyzer(slow_threshold=args.slow_threshold)
    root_cause_analyzer = RootCauseAnalyzer(
        db_slow_threshold=args.db_threshold,
        cache_miss_rate_threshold=args.cache_threshold,
        upstream_slow_threshold=args.upstream_threshold
    )
    
    overall_stats = stats_analyzer.get_overall_stats(logs)
    api_stats = stats_analyzer.analyze_by_api(logs)
    error_analysis = stats_analyzer.get_error_analysis(logs)
    root_causes = root_cause_analyzer.analyze(logs, api_stats)
    
    report = AnalysisReport(
        generated_at=datetime.now(),
        total_logs=len(logs),
        time_range_start=time_range_start,
        time_range_end=time_range_end,
        overall_stats=overall_stats,
        api_stats=api_stats,
        error_analysis=error_analysis,
        root_causes=root_causes
    )
    
    return report


def print_summary(report: AnalysisReport):
    print("=" * 60)
    print("API 延迟根因分析报告 - 摘要")
    print("=" * 60)
    
    print(f"\n生成时间: {report.generated_at.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"分析日志数: {report.total_logs}")
    print(f"时间范围: {report.time_range_start.strftime('%Y-%m-%d %H:%M:%S')} - {report.time_range_end.strftime('%Y-%m-%d %H:%M:%S')}")
    
    if 'response_time' in report.overall_stats:
        rt = report.overall_stats['response_time']
        print(f"\n响应时间统计:")
        print(f"  平均: {rt.mean:.3f}s")
        print(f"  P50:  {rt.p50:.3f}s")
        print(f"  P90:  {rt.p90:.3f}s")
        print(f"  P95:  {rt.p95:.3f}s")
        print(f"  P99:  {rt.p99:.3f}s")
    
    error_rate = report.error_analysis.get('error_rate', 0) * 100
    print(f"\n错误率: {error_rate:.2f}%")
    
    high_severity = sum(1 for rc in report.root_causes if rc.severity == 'high')
    medium_severity = sum(1 for rc in report.root_causes if rc.severity == 'medium')
    print(f"发现的问题:")
    print(f"  高严重程度: {high_severity} 个")
    print(f"  中严重程度: {medium_severity} 个")
    
    print("=" * 60)


def main():
    args = parse_args()
    
    if args.verbose:
        print(f"读取日志文件: {args.input_file}")
    
    parser = LogParser()
    try:
        logs = parser.parse_json_file(args.input_file)
    except Exception as e:
        print(f"错误: 无法解析日志文件 - {e}", file=sys.stderr)
        sys.exit(1)
    
    if not logs:
        print("错误: 没有读取到有效的日志数据", file=sys.stderr)
        sys.exit(1)
    
    if args.verbose:
        print(f"成功读取 {len(logs)} 条日志记录")
    
    try:
        report = analyze_logs(logs, args)
    except Exception as e:
        print(f"错误: 分析失败 - {e}", file=sys.stderr)
        sys.exit(1)
    
    print_summary(report)
    
    generate_json = not args.markdown_only
    generate_md = not args.json_only
    
    if generate_json:
        json_reporter = JsonReporter()
        json_path = f"{args.output}.json"
        try:
            json_reporter.generate(report, json_path)
            print(f"JSON 报告已生成: {json_path}")
        except Exception as e:
            print(f"警告: 生成 JSON 报告失败 - {e}", file=sys.stderr)
    
    if generate_md:
        md_reporter = MarkdownReporter()
        md_path = f"{args.output}.md"
        try:
            md_reporter.generate(report, md_path)
            print(f"Markdown 报告已生成: {md_path}")
        except Exception as e:
            print(f"警告: 生成 Markdown 报告失败 - {e}", file=sys.stderr)
    
    print("\n分析完成!")


if __name__ == '__main__':
    main()
