from typing import Dict, List
from datetime import datetime
from models import AnalysisReport, ApiStats, RootCause


class MarkdownReporter:
    def __init__(self):
        pass

    def generate(self, report: AnalysisReport, output_path: str):
        content = self._build_content(report)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return content

    def _build_content(self, report: AnalysisReport) -> str:
        sections = []
        
        sections.append(self._build_header(report))
        sections.append(self._build_summary(report))
        sections.append(self._build_overall_stats(report))
        sections.append(self._build_api_stats(report))
        sections.append(self._build_error_analysis(report))
        sections.append(self._build_root_causes(report))
        sections.append(self._build_footer())
        
        return '\n\n---\n\n'.join(sections)

    def _build_header(self, report: AnalysisReport) -> str:
        return f"""# API 延迟根因分析报告

**生成时间**: {report.generated_at.strftime('%Y-%m-%d %H:%M:%S')}

**分析时间范围**:
- 开始: {report.time_range_start.strftime('%Y-%m-%d %H:%M:%S')}
- 结束: {report.time_range_end.strftime('%Y-%m-%d %H:%M:%S')}

**分析日志总数**: {report.total_logs}
"""

    def _build_summary(self, report: AnalysisReport) -> str:
        lines = ["## 执行摘要"]
        
        overall = report.overall_stats.get('response_time')
        if overall:
            lines.append(f"""
### 整体性能指标

| 指标 | 值 |
|------|-----|
| 请求总数 | {overall.count} |
| 平均响应时间 | {overall.mean:.3f}s |
| P50 响应时间 | {overall.p50:.3f}s |
| P90 响应时间 | {overall.p90:.3f}s |
| P95 响应时间 | {overall.p95:.3f}s |
| P99 响应时间 | {overall.p99:.3f}s |
| 最大响应时间 | {overall.max:.3f}s |
| 最小响应时间 | {overall.min:.3f}s |
""")
        
        error_analysis = report.error_analysis
        if error_analysis:
            error_rate = error_analysis.get('error_rate', 0) * 100
            lines.append(f"""
### 错误率

- **总错误数**: {error_analysis.get('total_errors', 0)}
- **总请求数**: {error_analysis.get('total_requests', 0)}
- **错误率**: {error_rate:.2f}%
""")
        
        root_causes = report.root_causes
        if root_causes:
            high_severity = sum(1 for rc in root_causes if rc.severity == 'high')
            medium_severity = sum(1 for rc in root_causes if rc.severity == 'medium')
            lines.append(f"""
### 根因发现

- **高严重程度问题**: {high_severity} 个
- **中严重程度问题**: {medium_severity} 个
- **总问题数**: {len(root_causes)} 个
""")
        
        return '\n'.join(lines)

    def _build_overall_stats(self, report: AnalysisReport) -> str:
        lines = ["## 整体统计分析"]
        
        overall = report.overall_stats
        if 'response_time' in overall:
            rt = overall['response_time']
            lines.append(f"""
### 响应时间分布

| 分位数 | 时间 (秒) |
|--------|-----------|
| P50 | {rt.p50:.3f} |
| P90 | {rt.p90:.3f} |
| P95 | {rt.p95:.3f} |
| P99 | {rt.p99:.3f} |
| Min | {rt.min:.3f} |
| Max | {rt.max:.3f} |
| Mean | {rt.mean:.3f} |
""")
        
        if 'db_time' in overall:
            db = overall['db_time']
            lines.append(f"""
### 数据库耗时分布

| 分位数 | 时间 (秒) |
|--------|-----------|
| P50 | {db.p50:.3f} |
| P90 | {db.p90:.3f} |
| P95 | {db.p95:.3f} |
| P99 | {db.p99:.3f} |
| Min | {db.min:.3f} |
| Max | {db.max:.3f} |
| Mean | {db.mean:.3f} |
""")
        
        if 'upstream_time' in overall:
            upstream = overall['upstream_time']
            lines.append(f"""
### 上游服务耗时分布

| 分位数 | 时间 (秒) |
|--------|-----------|
| P50 | {upstream.p50:.3f} |
| P90 | {upstream.p90:.3f} |
| P95 | {upstream.p95:.3f} |
| P99 | {upstream.p99:.3f} |
| Min | {upstream.min:.3f} |
| Max | {upstream.max:.3f} |
| Mean | {upstream.mean:.3f} |
""")
        
        return '\n'.join(lines)

    def _build_api_stats(self, report: AnalysisReport) -> str:
        lines = ["## 按接口统计"]
        
        if not report.api_stats:
            lines.append("\n无接口统计数据。")
            return '\n'.join(lines)
        
        sorted_apis = sorted(
            report.api_stats.values(),
            key=lambda x: x.response_time_stats.p90,
            reverse=True
        )
        
        lines.append("""
### 接口性能排名 (按 P90 响应时间降序)

| 序号 | 接口路径 | 请求数 | P50 | P90 | P95 | P99 | 错误率 | 缓存命中率 |
|------|----------|--------|-----|-----|-----|-----|--------|------------|
""")
        
        for idx, stats in enumerate(sorted_apis, 1):
            error_rate = stats.error_rate * 100
            cache_hit_rate = stats.cache_hit_rate * 100
            lines.append(
                f"| {idx} | `{stats.path}` | {stats.total_requests} | "
                f"{stats.response_time_stats.p50:.3f}s | {stats.response_time_stats.p90:.3f}s | "
                f"{stats.response_time_stats.p95:.3f}s | {stats.response_time_stats.p99:.3f}s | "
                f"{error_rate:.2f}% | {cache_hit_rate:.2f}% |"
            )
        
        lines.append("\n")
        
        for stats in sorted_apis[:5]:
            lines.append(f"""
### 详细分析: `{stats.path}`

**请求统计**:
- 总请求数: {stats.total_requests}
- 错误数: {stats.error_count}
- 错误率: {stats.error_rate * 100:.2f}%
- 缓存命中率: {stats.cache_hit_rate * 100:.2f}% ({stats.cache_hit_count} 次命中, {stats.cache_miss_count} 次未命中)

**响应时间**:
| 分位数 | 时间 |
|--------|------|
| P50 | {stats.response_time_stats.p50:.3f}s |
| P90 | {stats.response_time_stats.p90:.3f}s |
| P95 | {stats.response_time_stats.p95:.3f}s |
| P99 | {stats.response_time_stats.p99:.3f}s |
| Min | {stats.response_time_stats.min:.3f}s |
| Max | {stats.response_time_stats.max:.3f}s |

**数据库耗时**:
| 分位数 | 时间 |
|--------|------|
| P50 | {stats.db_time_stats.p50:.3f}s |
| P90 | {stats.db_time_stats.p90:.3f}s |
| P99 | {stats.db_time_stats.p99:.3f}s |

**上游服务耗时**:
| 分位数 | 时间 |
|--------|------|
| P50 | {stats.upstream_time_stats.p50:.3f}s |
| P90 | {stats.upstream_time_stats.p90:.3f}s |
| P99 | {stats.upstream_time_stats.p99:.3f}s |
""")
        
        return '\n'.join(lines)

    def _build_error_analysis(self, report: AnalysisReport) -> str:
        lines = ["## 错误分析"]
        
        error_analysis = report.error_analysis
        if not error_analysis:
            lines.append("\n无错误数据。")
            return '\n'.join(lines)
        
        total_errors = error_analysis.get('total_errors', 0)
        total_requests = error_analysis.get('total_requests', 0)
        error_rate = error_analysis.get('error_rate', 0) * 100
        
        lines.append(f"""
**错误概览**:
- 总错误数: {total_errors}
- 总请求数: {total_requests}
- 错误率: {error_rate:.2f}%
""")
        
        status_dist = error_analysis.get('status_code_distribution', {})
        if status_dist:
            lines.append("""
### 状态码分布

| 状态码 | 数量 | 占比 |
|--------|------|------|
""")
            for code, count in sorted(status_dist.items(), key=lambda x: -x[1]):
                ratio = (count / total_errors * 100) if total_errors > 0 else 0
                lines.append(f"| {code} | {count} | {ratio:.2f}% |")
        
        error_by_api = error_analysis.get('error_by_api', {})
        if error_by_api:
            lines.append("""
### 按接口错误分布

| 接口 | 错误数 |
|------|--------|
""")
            for path, count in sorted(error_by_api.items(), key=lambda x: -x[1]):
                lines.append(f"| `{path}` | {count} |")
        
        return '\n'.join(lines)

    def _build_root_causes(self, report: AnalysisReport) -> str:
        lines = ["## 根因分析"]
        
        root_causes = report.root_causes
        if not root_causes:
            lines.append("\n**未发现明显的根因问题。**")
            return '\n'.join(lines)
        
        high_severity = [rc for rc in root_causes if rc.severity == 'high']
        medium_severity = [rc for rc in root_causes if rc.severity == 'medium']
        
        if high_severity:
            lines.append("""
### 🔴 高严重程度问题
""")
            for rc in high_severity:
                lines.append(self._format_root_cause(rc))
        
        if medium_severity:
            lines.append("""
### 🟡 中严重程度问题
""")
            for rc in medium_severity:
                lines.append(self._format_root_cause(rc))
        
        return '\n'.join(lines)

    def _format_root_cause(self, rc: RootCause) -> str:
        lines = [f"""
#### [{rc.category}] {rc.description}

**严重程度**: {rc.severity.upper()}

**证据**:
"""]
        
        for key, value in rc.evidence.items():
            key_display = key.replace('_', ' ').title()
            lines.append(f"- **{key_display}**: {value}")
        
        if rc.affected_traces:
            lines.append(f"""
**受影响的 Trace ID (示例)**:
- {', '.join(rc.affected_traces[:5])}
""")
        
        return '\n'.join(lines)

    def _build_footer(self) -> str:
        return """## 说明

- **P50**: 50% 的请求在该时间内完成（中位数）
- **P90**: 90% 的请求在该时间内完成
- **P95**: 95% 的请求在该时间内完成
- **P99**: 99% 的请求在该时间内完成

报告由 API 延迟根因分析工具自动生成。
"""
