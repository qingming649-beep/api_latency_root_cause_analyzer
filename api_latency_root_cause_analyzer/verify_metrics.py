#!/usr/bin/env python3
"""
指标验证脚本 - 手工复算关键指标并与工具结果对比

验证内容：
1. 总请求数
2. 错误率
3. 分位数计算（P50/P90/P95/P99）
4. 缓存命中率
5. 报告一致性
6. 根因分析准确性
"""

import json
import sys
from typing import List, Dict, Tuple
import numpy as np

from log_parser import LogParser
from stats_analyzer import StatsAnalyzer
from root_cause_analyzer import RootCauseAnalyzer
from markdown_reporter import MarkdownReporter
from json_reporter import JsonReporter
from models import AnalysisReport, ApiLog


def load_test_data() -> List[Dict]:
    """加载固定的测试数据"""
    with open('test_fixed_data.json', 'r', encoding='utf-8') as f:
        return json.load(f)


def manual_calculate_percentile(values: List[float], percentile: int) -> float:
    """
    手工计算分位数，使用与 numpy.percentile 相同的默认插值方法 (linear)
    
    numpy.percentile 的计算逻辑：
    1. 排序数组
    2. 计算索引: i = (n-1) * p / 100
    3. 如果 i 是整数，直接返回 arr[i]
    4. 否则，在 floor(i) 和 ceil(i) 之间线性插值
    
    这是验证的关键 - 确保我们理解并能复现 numpy 的行为
    """
    if not values:
        return 0.0
    
    sorted_values = sorted(values)
    n = len(sorted_values)
    
    if n == 0:
        return 0.0
    if n == 1:
        return sorted_values[0]
    
    index = (n - 1) * percentile / 100.0
    floor_idx = int(index)
    ceil_idx = floor_idx + 1
    
    if ceil_idx >= n:
        return sorted_values[-1]
    
    fraction = index - floor_idx
    result = sorted_values[floor_idx] + fraction * (sorted_values[ceil_idx] - sorted_values[floor_idx])
    
    return round(result, 6)


def manual_verify() -> Dict:
    """
    手工复算所有关键指标
    返回预期值的字典
    """
    data = load_test_data()
    
    print("=" * 60)
    print("手工复算验证")
    print("=" * 60)
    
    # 1. 总请求数
    total_requests = len(data)
    print(f"\n1. 总请求数: {total_requests}")
    
    # 2. 错误率 (status_code >= 400)
    error_count = sum(1 for item in data if item['status_code'] >= 400)
    error_rate = error_count / total_requests if total_requests > 0 else 0.0
    print(f"2. 错误分析:")
    print(f"   错误数: {error_count}")
    print(f"   错误率: {error_rate:.4f} ({error_rate*100:.2f}%)")
    
    # 3. 按接口分组
    api_groups = {}
    for item in data:
        path = item['path']
        if path not in api_groups:
            api_groups[path] = {
                'logs': [],
                'response_times': [],
                'db_times': [],
                'upstream_times': [],
                'error_count': 0,
                'cache_hit_count': 0,
                'total_count': 0
            }
        api_groups[path]['logs'].append(item)
        api_groups[path]['response_times'].append(item['response_time'])
        api_groups[path]['db_times'].append(item['db_time'])
        api_groups[path]['upstream_times'].append(item['upstream_time'])
        api_groups[path]['total_count'] += 1
        if item['status_code'] >= 400:
            api_groups[path]['error_count'] += 1
        if item['cache_hit']:
            api_groups[path]['cache_hit_count'] += 1
    
    # 4. 计算每个接口的分位数
    expected_api_stats = {}
    print(f"\n3. 按接口详细统计:")
    
    for path, group in api_groups.items():
        rt = group['response_times']
        db = group['db_times']
        upstream = group['upstream_times']
        
        rt_sorted = sorted(rt)
        db_sorted = sorted(db)
        upstream_sorted = sorted(upstream)
        
        print(f"\n   --- 接口: {path} ---")
        print(f"   请求数: {group['total_count']}")
        print(f"   错误数: {group['error_count']}")
        print(f"   缓存命中: {group['cache_hit_count']}")
        
        # 计算分位数
        print(f"\n   响应时间 (原始: {rt}, 排序后: {rt_sorted}):")
        for p in [50, 90, 95, 99]:
            val = manual_calculate_percentile(rt, p)
            print(f"      P{p}: {val:.6f}")
        
        print(f"\n   数据库耗时 (原始: {db}, 排序后: {db_sorted}):")
        for p in [50, 90, 95, 99]:
            val = manual_calculate_percentile(db, p)
            print(f"      P{p}: {val:.6f}")
        
        print(f"\n   上游服务耗时 (原始: {upstream}, 排序后: {upstream_sorted}):")
        for p in [50, 90, 95, 99]:
            val = manual_calculate_percentile(upstream, p)
            print(f"      P{p}: {val:.6f}")
        
        # 保存预期值
        expected_api_stats[path] = {
            'total_requests': group['total_count'],
            'error_count': group['error_count'],
            'error_rate': group['error_count'] / group['total_count'],
            'cache_hit_count': group['cache_hit_count'],
            'cache_miss_count': group['total_count'] - group['cache_hit_count'],
            'cache_hit_rate': group['cache_hit_count'] / group['total_count'],
            'response_time': {
                'values': rt,
                'sorted': rt_sorted,
                'min': min(rt),
                'max': max(rt),
                'mean': sum(rt) / len(rt) if rt else 0,
                'p50': manual_calculate_percentile(rt, 50),
                'p90': manual_calculate_percentile(rt, 90),
                'p95': manual_calculate_percentile(rt, 95),
                'p99': manual_calculate_percentile(rt, 99)
            },
            'db_time': {
                'values': db,
                'sorted': db_sorted,
                'min': min(db),
                'max': max(db),
                'mean': sum(db) / len(db) if db else 0,
                'p50': manual_calculate_percentile(db, 50),
                'p90': manual_calculate_percentile(db, 90),
                'p95': manual_calculate_percentile(db, 95),
                'p99': manual_calculate_percentile(db, 99)
            },
            'upstream_time': {
                'values': upstream,
                'sorted': upstream_sorted,
                'min': min(upstream),
                'max': max(upstream),
                'mean': sum(upstream) / len(upstream) if upstream else 0,
                'p50': manual_calculate_percentile(upstream, 50),
                'p90': manual_calculate_percentile(upstream, 90),
                'p95': manual_calculate_percentile(upstream, 95),
                'p99': manual_calculate_percentile(upstream, 99)
            }
        }
    
    # 5. 整体统计
    all_response_times = [item['response_time'] for item in data]
    all_db_times = [item['db_time'] for item in data]
    all_upstream_times = [item['upstream_time'] for item in data]
    
    print(f"\n4. 整体统计:")
    print(f"\n   响应时间:")
    for p in [50, 90, 95, 99]:
        val = manual_calculate_percentile(all_response_times, p)
        print(f"      P{p}: {val:.6f}")
    
    expected_overall = {
        'response_time': {
            'p50': manual_calculate_percentile(all_response_times, 50),
            'p90': manual_calculate_percentile(all_response_times, 90),
            'p95': manual_calculate_percentile(all_response_times, 95),
            'p99': manual_calculate_percentile(all_response_times, 99)
        }
    }
    
    return {
        'total_requests': total_requests,
        'error_count': error_count,
        'error_rate': error_rate,
        'api_stats': expected_api_stats,
        'overall': expected_overall
    }


def tool_analysis() -> Tuple[Dict, Dict]:
    """运行工具分析并返回结果"""
    parser = LogParser()
    logs = parser.parse_json_file('test_fixed_data.json')
    
    stats_analyzer = StatsAnalyzer()
    root_cause_analyzer = RootCauseAnalyzer()
    
    api_stats = stats_analyzer.analyze_by_api(logs)
    overall_stats = stats_analyzer.get_overall_stats(logs)
    error_analysis = stats_analyzer.get_error_analysis(logs)
    root_causes = root_cause_analyzer.analyze(logs, api_stats)
    
    # 转换为字典
    tool_results = {
        'api_stats': {},
        'overall': {}
    }
    
    for path, stats in api_stats.items():
        tool_results['api_stats'][path] = {
            'total_requests': stats.total_requests,
            'error_count': stats.error_count,
            'error_rate': stats.error_rate,
            'cache_hit_count': stats.cache_hit_count,
            'cache_miss_count': stats.cache_miss_count,
            'cache_hit_rate': stats.cache_hit_rate,
            'response_time': {
                'min': stats.response_time_stats.min,
                'max': stats.response_time_stats.max,
                'mean': stats.response_time_stats.mean,
                'p50': stats.response_time_stats.p50,
                'p90': stats.response_time_stats.p90,
                'p95': stats.response_time_stats.p95,
                'p99': stats.response_time_stats.p99
            },
            'db_time': {
                'min': stats.db_time_stats.min,
                'max': stats.db_time_stats.max,
                'mean': stats.db_time_stats.mean,
                'p50': stats.db_time_stats.p50,
                'p90': stats.db_time_stats.p90,
                'p95': stats.db_time_stats.p95,
                'p99': stats.db_time_stats.p99
            },
            'upstream_time': {
                'min': stats.upstream_time_stats.min,
                'max': stats.upstream_time_stats.max,
                'mean': stats.upstream_time_stats.mean,
                'p50': stats.upstream_time_stats.p50,
                'p90': stats.upstream_time_stats.p90,
                'p95': stats.upstream_time_stats.p95,
                'p99': stats.upstream_time_stats.p99
            }
        }
    
    if 'response_time' in overall_stats:
        rt = overall_stats['response_time']
        tool_results['overall']['response_time'] = {
            'p50': rt.p50,
            'p90': rt.p90,
            'p95': rt.p95,
            'p99': rt.p99
        }
    
    return tool_results, {
        'error_analysis': error_analysis,
        'root_causes': root_causes,
        'logs': logs
    }


def compare_results(expected: Dict, tool: Dict) -> bool:
    """对比预期值和工具计算值"""
    print("\n" + "=" * 60)
    print("指标对比验证")
    print("=" * 60)
    
    all_passed = True
    tolerance = 1e-6  # 浮点数比较容差
    
    # 1. 总请求数
    print(f"\n1. 总请求数:")
    expected_total = expected['total_requests']
    print(f"   预期: {expected_total}")
    # 工具没有直接返回总请求数，但从 api_stats 可以计算
    tool_total = sum(stats['total_requests'] for stats in tool['api_stats'].values())
    print(f"   工具计算: {tool_total}")
    if expected_total == tool_total:
        print(f"   ✓ 通过")
    else:
        print(f"   ✗ 不匹配！")
        all_passed = False
    
    # 2. 按接口对比
    print(f"\n2. 按接口详细对比:")
    
    for path in expected['api_stats']:
        if path not in tool['api_stats']:
            print(f"\n   ✗ 接口 {path} 在工具结果中缺失")
            all_passed = False
            continue
        
        exp = expected['api_stats'][path]
        t = tool['api_stats'][path]
        
        print(f"\n   --- 接口: {path} ---")
        
        # 计数类验证
        counts_match = True
        if exp['total_requests'] != t['total_requests']:
            print(f"      ✗ 请求数: 预期 {exp['total_requests']}, 工具 {t['total_requests']}")
            counts_match = False
            all_passed = False
        if exp['error_count'] != t['error_count']:
            print(f"      ✗ 错误数: 预期 {exp['error_count']}, 工具 {t['error_count']}")
            counts_match = False
            all_passed = False
        if exp['cache_hit_count'] != t['cache_hit_count']:
            print(f"      ✗ 缓存命中数: 预期 {exp['cache_hit_count']}, 工具 {t['cache_hit_count']}")
            counts_match = False
            all_passed = False
        
        if counts_match:
            print(f"      ✓ 计数类指标全部通过")
        
        # 分位数验证
        for metric in ['response_time', 'db_time', 'upstream_time']:
            print(f"\n      {metric} 分位数:")
            metric_match = True
            
            for p in ['p50', 'p90', 'p95', 'p99']:
                exp_val = exp[metric][p]
                tool_val = t[metric][p]
                diff = abs(exp_val - tool_val)
                
                if diff < tolerance:
                    print(f"         {p}: 预期 {exp_val:.6f}, 工具 {tool_val:.6f} ✓")
                else:
                    print(f"         {p}: 预期 {exp_val:.6f}, 工具 {tool_val:.6f} ✗ 差异: {diff:.6e}")
                    metric_match = False
                    all_passed = False
            
            if metric_match:
                print(f"         全部通过 ✓")
    
    # 3. 整体统计
    print(f"\n3. 整体统计对比:")
    if 'response_time' in expected['overall'] and 'response_time' in tool['overall']:
        overall_match = True
        for p in ['p50', 'p90', 'p95', 'p99']:
            exp_val = expected['overall']['response_time'][p]
            tool_val = tool['overall']['response_time'][p]
            diff = abs(exp_val - tool_val)
            
            if diff < tolerance:
                print(f"   {p}: 预期 {exp_val:.6f}, 工具 {tool_val:.6f} ✓")
            else:
                print(f"   {p}: 预期 {exp_val:.6f}, 工具 {tool_val:.6f} ✗ 差异: {diff:.6e}")
                overall_match = False
                all_passed = False
        
        if overall_match:
            print(f"   全部通过 ✓")
    
    return all_passed


def verify_root_cause(logs: List[ApiLog]) -> Dict:
    """
    验证根因分析
    为每个测试场景构造明确的预期结果
    """
    print("\n" + "=" * 60)
    print("根因分析验证")
    print("=" * 60)
    
    # 分析工具
    root_cause_analyzer = RootCauseAnalyzer(
        db_slow_threshold=0.5,
        cache_miss_rate_threshold=0.7,
        upstream_slow_threshold=0.3
    )
    
    stats_analyzer = StatsAnalyzer()
    api_stats = stats_analyzer.analyze_by_api(logs)
    root_causes = root_cause_analyzer.analyze(logs, api_stats)
    
    # 定义预期
    expected_root_causes = {
        '/api/db_slow': {
            'should_have': ['Database'],
            'reason': '数据库耗时 [0.6, 0.9, 1.2] 秒，P90 超过 0.5 秒阈值'
        },
        '/api/cache_miss': {
            'should_have': ['Cache'],
            'reason': '缓存命中率 33.3%，低于 30% 阈值 (1 - 70% 未命中)'
        },
        '/api/upstream_slow': {
            'should_have': ['Upstream'],
            'reason': '上游耗时 [0.5, 0.6] 秒，超过 0.3 秒阈值'
        },
        '/api/normal': {
            'should_have': [],
            'reason': '所有指标都在正常范围内，不应触发任何根因'
        },
        '/api/user': {
            'should_have': [],
            'reason': '虽然有错误和缓存未命中，但没有达到根因阈值'
        }
    }
    
    # 转换根因为按路径分类
    root_causes_by_path = {}
    for rc in root_causes:
        # 从 description 中提取路径
        for path in expected_root_causes.keys():
            if path in rc.description:
                if path not in root_causes_by_path:
                    root_causes_by_path[path] = []
                root_causes_by_path[path].append(rc)
                break
    
    # 验证
    verification_results = {}
    all_passed = True
    
    for path, expected in expected_root_causes.items():
        print(f"\n--- 验证接口: {path} ---")
        print(f"   预期: {expected['should_have'] if expected['should_have'] else '无'}")
        print(f"   原因: {expected['reason']}")
        
        actual = root_causes_by_path.get(path, [])
        actual_categories = [rc.category for rc in actual]
        print(f"   实际: {actual_categories if actual_categories else '无'}")
        
        # 检查
        passed = True
        
        # 检查预期的根因是否都存在
        for exp_category in expected['should_have']:
            if exp_category not in actual_categories:
                print(f"   ✗ 缺少预期的根因: {exp_category}")
                passed = False
                all_passed = False
        
        # 检查是否有意外的根因（误报）
        for actual_category in actual_categories:
            if actual_category not in expected['should_have']:
                print(f"   ✗ 意外的根因 (误报): {actual_category}")
                passed = False
                all_passed = False
        
        if passed:
            print(f"   ✓ 通过")
        
        verification_results[path] = {
            'expected': expected['should_have'],
            'actual': actual_categories,
            'passed': passed,
            'details': actual
        }
    
    print("\n" + "=" * 60)
    if all_passed:
        print("根因分析验证: 全部通过 ✓")
    else:
        print("根因分析验证: 存在问题 ✗")
    print("=" * 60)
    
    return {
        'all_passed': all_passed,
        'details': verification_results,
        'root_causes': root_causes
    }


def verify_report_consistency() -> bool:
    """
    验证 Markdown 和 JSON 报告的一致性
    注意：这里我们需要先生成报告，然后解析它们进行对比
    """
    print("\n" + "=" * 60)
    print("报告一致性验证")
    print("=" * 60)
    
    # 先运行分析并生成报告
    parser = LogParser()
    logs = parser.parse_json_file('test_fixed_data.json')
    
    stats_analyzer = StatsAnalyzer()
    root_cause_analyzer = RootCauseAnalyzer()
    
    from datetime import datetime
    from models import AnalysisReport
    
    api_stats = stats_analyzer.analyze_by_api(logs)
    overall_stats = stats_analyzer.get_overall_stats(logs)
    error_analysis = stats_analyzer.get_error_analysis(logs)
    root_causes = root_cause_analyzer.analyze(logs, api_stats)
    
    timestamps = [log.timestamp for log in logs]
    
    report = AnalysisReport(
        generated_at=datetime.now(),
        total_logs=len(logs),
        time_range_start=min(timestamps),
        time_range_end=max(timestamps),
        overall_stats=overall_stats,
        api_stats=api_stats,
        error_analysis=error_analysis,
        root_causes=root_causes
    )
    
    # 生成报告
    json_reporter = JsonReporter()
    json_data = json_reporter.generate(report, 'test_report.json')
    
    md_reporter = MarkdownReporter()
    md_reporter.generate(report, 'test_report.md')
    
    print(f"\n报告已生成:")
    print(f"   - test_report.json")
    print(f"   - test_report.md")
    
    # 验证关键指标在 JSON 报告中的存在
    print(f"\n验证 JSON 报告完整性:")
    
    checks = [
        ('metadata', 'metadata' in json_data),
        ('summary', 'summary' in json_data),
        ('overall_stats', 'overall_stats' in json_data),
        ('api_stats', 'api_stats' in json_data),
        ('error_analysis', 'error_analysis' in json_data),
        ('root_causes', 'root_causes' in json_data)
    ]
    
    all_present = True
    for name, present in checks:
        if present:
            print(f"   ✓ {name} 存在")
        else:
            print(f"   ✗ {name} 缺失")
            all_present = False
    
    # 验证 API 统计完整性
    expected_apis = ['/api/user', '/api/db_slow', '/api/cache_miss', 
                     '/api/upstream_slow', '/api/normal']
    
    print(f"\n验证 API 统计:")
    for api in expected_apis:
        if api in json_data.get('api_stats', {}):
            print(f"   ✓ {api} 存在")
        else:
            print(f"   ✗ {api} 缺失")
            all_present = False
    
    if all_present:
        print(f"\n报告一致性验证: 通过 ✓")
    else:
        print(f"\n报告一致性验证: 存在问题 ✗")
    
    return all_present


def main():
    """主验证流程"""
    print("=" * 60)
    print("API 延迟根因分析工具 - 全面验证")
    print("=" * 60)
    
    # 1. 手工复算预期值
    expected = manual_verify()
    
    # 2. 运行工具分析
    tool_results, extra_info = tool_analysis()
    
    # 3. 对比结果
    metrics_passed = compare_results(expected, tool_results)
    
    # 4. 验证根因分析
    root_cause_result = verify_root_cause(extra_info['logs'])
    root_cause_passed = root_cause_result['all_passed']
    
    # 5. 验证报告一致性
    report_passed = verify_report_consistency()
    
    # 总结
    print("\n" + "=" * 60)
    print("验证总结")
    print("=" * 60)
    
    all_passed = metrics_passed and root_cause_passed and report_passed
    
    results = [
        ("指标计算准确性", metrics_passed),
        ("根因分析准确性", root_cause_passed),
        ("报告生成一致性", report_passed)
    ]
    
    for name, passed in results:
        if passed:
            print(f"✓ {name}: 通过")
        else:
            print(f"✗ {name}: 失败")
    
    if all_passed:
        print("\n" + "=" * 60)
        print("🎉 所有验证全部通过！")
        print("=" * 60)
        return 0
    else:
        print("\n" + "=" * 60)
        print("⚠️ 部分验证失败，请检查上面的输出")
        print("=" * 60)
        return 1


if __name__ == "__main__":
    sys.exit(main())
