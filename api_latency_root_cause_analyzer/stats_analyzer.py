from typing import List, Dict, Optional
import numpy as np
from datetime import datetime
from collections import defaultdict
from models import ApiLog, LatencyStats, ApiStats


class StatsAnalyzer:
    def __init__(self, slow_threshold: float = 1.0):
        self.slow_threshold = slow_threshold

    def calculate_latency_stats(self, values: List[float]) -> LatencyStats:
        if not values:
            return LatencyStats(
                min=0.0, max=0.0, mean=0.0,
                p50=0.0, p90=0.0, p95=0.0, p99=0.0, count=0
            )
        
        arr = np.array(values, dtype=np.float64)
        return LatencyStats(
            min=float(np.min(arr)),
            max=float(np.max(arr)),
            mean=float(np.mean(arr)),
            p50=float(np.percentile(arr, 50)),
            p90=float(np.percentile(arr, 90)),
            p95=float(np.percentile(arr, 95)),
            p99=float(np.percentile(arr, 99)),
            count=len(values)
        )

    def analyze_by_api(self, logs: List[ApiLog]) -> Dict[str, ApiStats]:
        api_logs = defaultdict(list)
        for log in logs:
            api_logs[log.path].append(log)
        
        api_stats = {}
        for path, log_list in api_logs.items():
            response_times = [log.response_time for log in log_list]
            db_times = [log.db_time for log in log_list]
            upstream_times = [log.upstream_time for log in log_list]
            
            error_count = sum(1 for log in log_list if log.status_code >= 400)
            cache_hit_count = sum(1 for log in log_list if log.cache_hit)
            cache_miss_count = len(log_list) - cache_hit_count
            
            api_stats[path] = ApiStats(
                path=path,
                total_requests=len(log_list),
                error_count=error_count,
                error_rate=error_count / len(log_list) if log_list else 0.0,
                response_time_stats=self.calculate_latency_stats(response_times),
                db_time_stats=self.calculate_latency_stats(db_times),
                upstream_time_stats=self.calculate_latency_stats(upstream_times),
                cache_hit_count=cache_hit_count,
                cache_miss_count=cache_miss_count,
                cache_hit_rate=cache_hit_count / len(log_list) if log_list else 0.0
            )
        
        return api_stats

    def get_overall_stats(self, logs: List[ApiLog]) -> Dict[str, LatencyStats]:
        if not logs:
            return {}
        
        response_times = [log.response_time for log in logs]
        db_times = [log.db_time for log in logs]
        upstream_times = [log.upstream_time for log in logs]
        
        return {
            'response_time': self.calculate_latency_stats(response_times),
            'db_time': self.calculate_latency_stats(db_times),
            'upstream_time': self.calculate_latency_stats(upstream_times)
        }

    def get_error_analysis(self, logs: List[ApiLog]) -> Dict:
        error_logs = [log for log in logs if log.status_code >= 400]
        status_code_counts = defaultdict(int)
        error_by_api = defaultdict(int)
        
        for log in error_logs:
            status_code_counts[log.status_code] += 1
            error_by_api[log.path] += 1
        
        total_errors = len(error_logs)
        total_requests = len(logs)
        
        return {
            'total_errors': total_errors,
            'total_requests': total_requests,
            'error_rate': total_errors / total_requests if total_requests > 0 else 0.0,
            'status_code_distribution': dict(status_code_counts),
            'error_by_api': dict(error_by_api)
        }

    def get_slow_endpoints(self, api_stats: Dict[str, ApiStats], threshold: float = None) -> List[ApiStats]:
        if threshold is None:
            threshold = self.slow_threshold
        
        slow_apis = []
        for path, stats in api_stats.items():
            if stats.response_time_stats.p90 > threshold:
                slow_apis.append(stats)
        
        slow_apis.sort(key=lambda x: x.response_time_stats.p90, reverse=True)
        return slow_apis
