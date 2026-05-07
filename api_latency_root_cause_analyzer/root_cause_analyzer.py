from typing import List, Dict
from collections import defaultdict
import numpy as np
from models import ApiLog, ApiStats, RootCause


class RootCauseAnalyzer:
    def __init__(self, 
                 db_slow_threshold: float = 0.5,
                 cache_miss_rate_threshold: float = 0.7,
                 upstream_slow_threshold: float = 0.3):
        self.db_slow_threshold = db_slow_threshold
        self.cache_miss_rate_threshold = cache_miss_rate_threshold
        self.upstream_slow_threshold = upstream_slow_threshold

    def analyze(self, logs: List[ApiLog], api_stats: Dict[str, ApiStats]) -> List[RootCause]:
        root_causes = []
        
        db_causes = self._analyze_database_issues(logs, api_stats)
        root_causes.extend(db_causes)
        
        cache_causes = self._analyze_cache_issues(logs, api_stats)
        root_causes.extend(cache_causes)
        
        upstream_causes = self._analyze_upstream_issues(logs, api_stats)
        root_causes.extend(upstream_causes)
        
        combined_causes = self._analyze_combined_issues(logs, api_stats)
        root_causes.extend(combined_causes)
        
        return root_causes

    def _analyze_database_issues(self, logs: List[ApiLog], api_stats: Dict[str, ApiStats]) -> List[RootCause]:
        causes = []
        
        for path, stats in api_stats.items():
            if stats.db_time_stats.p90 > self.db_slow_threshold:
                affected_logs = [log for log in logs if log.path == path and log.db_time > self.db_slow_threshold]
                affected_traces = [log.trace_id for log in affected_logs[:10]]
                
                severity = 'high' if stats.db_time_stats.p99 > self.db_slow_threshold * 2 else 'medium'
                
                causes.append(RootCause(
                    category='Database',
                    severity=severity,
                    description=f'接口 {path} 数据库查询缓慢',
                    evidence={
                        'p50_db_time': round(stats.db_time_stats.p50, 3),
                        'p90_db_time': round(stats.db_time_stats.p90, 3),
                        'p99_db_time': round(stats.db_time_stats.p99, 3),
                        'max_db_time': round(stats.db_time_stats.max, 3),
                        'slow_query_count': len(affected_logs),
                        'threshold': self.db_slow_threshold
                    },
                    affected_traces=affected_traces
                ))
        
        return causes

    def _analyze_cache_issues(self, logs: List[ApiLog], api_stats: Dict[str, ApiStats]) -> List[RootCause]:
        causes = []
        
        for path, stats in api_stats.items():
            if stats.cache_hit_rate < (1 - self.cache_miss_rate_threshold):
                affected_logs = [log for log in logs if log.path == path and not log.cache_hit]
                affected_traces = [log.trace_id for log in affected_logs[:10]]
                
                severity = 'high' if stats.cache_hit_rate < 0.2 else 'medium'
                
                causes.append(RootCause(
                    category='Cache',
                    severity=severity,
                    description=f'接口 {path} 缓存命中率过低',
                    evidence={
                        'cache_hit_rate': round(stats.cache_hit_rate, 3),
                        'cache_hit_count': stats.cache_hit_count,
                        'cache_miss_count': stats.cache_miss_count,
                        'threshold': round(1 - self.cache_miss_rate_threshold, 3)
                    },
                    affected_traces=affected_traces
                ))
                
                cache_miss_logs = [log for log in logs if log.path == path and not log.cache_hit]
                if cache_miss_logs:
                    avg_response_without_cache = np.mean([log.response_time for log in cache_miss_logs])
                    cache_hit_logs = [log for log in logs if log.path == path and log.cache_hit]
                    if cache_hit_logs:
                        avg_response_with_cache = np.mean([log.response_time for log in cache_hit_logs])
                        if avg_response_without_cache > avg_response_with_cache * 1.5:
                            causes.append(RootCause(
                                category='Cache',
                                severity='high',
                                description=f'接口 {path} 缓存未命中导致响应时间显著增加',
                                evidence={
                                    'avg_response_with_cache': round(avg_response_with_cache, 3),
                                    'avg_response_without_cache': round(avg_response_without_cache, 3),
                                    'performance_impact': round(avg_response_without_cache / avg_response_with_cache, 2)
                                },
                                affected_traces=affected_traces
                            ))
        
        return causes

    def _analyze_upstream_issues(self, logs: List[ApiLog], api_stats: Dict[str, ApiStats]) -> List[RootCause]:
        causes = []
        
        for path, stats in api_stats.items():
            if stats.upstream_time_stats.p90 > self.upstream_slow_threshold:
                affected_logs = [log for log in logs if log.path == path and log.upstream_time > self.upstream_slow_threshold]
                affected_traces = [log.trace_id for log in affected_logs[:10]]
                
                total_response_p90 = stats.response_time_stats.p90
                upstream_ratio = stats.upstream_time_stats.p90 / total_response_p90 if total_response_p90 > 0 else 0
                
                severity = 'high' if upstream_ratio > 0.6 else 'medium'
                
                causes.append(RootCause(
                    category='Upstream',
                    severity=severity,
                    description=f'接口 {path} 上游服务调用缓慢',
                    evidence={
                        'p50_upstream_time': round(stats.upstream_time_stats.p50, 3),
                        'p90_upstream_time': round(stats.upstream_time_stats.p90, 3),
                        'p99_upstream_time': round(stats.upstream_time_stats.p99, 3),
                        'max_upstream_time': round(stats.upstream_time_stats.max, 3),
                        'upstream_time_ratio': round(upstream_ratio, 2),
                        'threshold': self.upstream_slow_threshold
                    },
                    affected_traces=affected_traces
                ))
        
        return causes

    def _analyze_combined_issues(self, logs: List[ApiLog], api_stats: Dict[str, ApiStats]) -> List[RootCause]:
        causes = []
        
        for path, stats in api_stats.items():
            combined_issues = []
            
            if stats.db_time_stats.p90 > self.db_slow_threshold:
                combined_issues.append('数据库慢')
            if stats.cache_hit_rate < (1 - self.cache_miss_rate_threshold):
                combined_issues.append('缓存命中率低')
            if stats.upstream_time_stats.p90 > self.upstream_slow_threshold:
                combined_issues.append('上游服务慢')
            
            if len(combined_issues) >= 2:
                affected_logs = [log for log in logs if log.path == path and (
                    log.db_time > self.db_slow_threshold or
                    not log.cache_hit or
                    log.upstream_time > self.upstream_slow_threshold
                )]
                affected_traces = [log.trace_id for log in affected_logs[:10]]
                
                causes.append(RootCause(
                    category='Combined',
                    severity='high',
                    description=f'接口 {path} 存在多个性能问题',
                    evidence={
                        'issues': combined_issues,
                        'total_issues': len(combined_issues),
                        'response_time_p90': round(stats.response_time_stats.p90, 3),
                        'response_time_p99': round(stats.response_time_stats.p99, 3)
                    },
                    affected_traces=affected_traces
                ))
        
        return causes
