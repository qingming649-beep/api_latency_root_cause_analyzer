import json
from typing import Dict
from datetime import datetime
from models import AnalysisReport, ApiStats, LatencyStats, RootCause


class JsonReporter:
    def __init__(self, indent: int = 2):
        self.indent = indent

    def generate(self, report: AnalysisReport, output_path: str):
        report_dict = self._report_to_dict(report)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report_dict, f, indent=self.indent, ensure_ascii=False, default=self._default_json_encoder)
        return report_dict

    def _default_json_encoder(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        raise TypeError(f"Object of type {obj.__class__.__name__} is not JSON serializable")

    def _report_to_dict(self, report: AnalysisReport) -> Dict:
        return {
            'metadata': {
                'generated_at': report.generated_at,
                'time_range': {
                    'start': report.time_range_start,
                    'end': report.time_range_end
                },
                'total_logs': report.total_logs
            },
            'summary': self._build_summary(report),
            'overall_stats': self._latency_stats_dict(report.overall_stats),
            'api_stats': self._api_stats_dict(report.api_stats),
            'error_analysis': report.error_analysis,
            'root_causes': self._root_causes_dict(report.root_causes)
        }

    def _build_summary(self, report: AnalysisReport) -> Dict:
        summary = {}
        
        if 'response_time' in report.overall_stats:
            rt = report.overall_stats['response_time']
            summary['response_time'] = {
                'count': rt.count,
                'mean': rt.mean,
                'p50': rt.p50,
                'p90': rt.p90,
                'p95': rt.p95,
                'p99': rt.p99,
                'min': rt.min,
                'max': rt.max
            }
        
        error_analysis = report.error_analysis
        if error_analysis:
            summary['errors'] = {
                'total_errors': error_analysis.get('total_errors', 0),
                'total_requests': error_analysis.get('total_requests', 0),
                'error_rate': error_analysis.get('error_rate', 0)
            }
        
        root_causes = report.root_causes
        if root_causes:
            summary['root_causes'] = {
                'total': len(root_causes),
                'by_severity': {
                    'high': sum(1 for rc in root_causes if rc.severity == 'high'),
                    'medium': sum(1 for rc in root_causes if rc.severity == 'medium'),
                    'low': sum(1 for rc in root_causes if rc.severity == 'low')
                }
            }
        
        return summary

    def _latency_stats_dict(self, stats_dict: Dict[str, LatencyStats]) -> Dict:
        result = {}
        for key, stats in stats_dict.items():
            result[key] = {
                'min': stats.min,
                'max': stats.max,
                'mean': stats.mean,
                'p50': stats.p50,
                'p90': stats.p90,
                'p95': stats.p95,
                'p99': stats.p99,
                'count': stats.count
            }
        return result

    def _api_stats_dict(self, api_stats: Dict[str, ApiStats]) -> Dict:
        result = {}
        for path, stats in api_stats.items():
            result[path] = {
                'path': stats.path,
                'total_requests': stats.total_requests,
                'error_count': stats.error_count,
                'error_rate': stats.error_rate,
                'response_time_stats': {
                    'min': stats.response_time_stats.min,
                    'max': stats.response_time_stats.max,
                    'mean': stats.response_time_stats.mean,
                    'p50': stats.response_time_stats.p50,
                    'p90': stats.response_time_stats.p90,
                    'p95': stats.response_time_stats.p95,
                    'p99': stats.response_time_stats.p99,
                    'count': stats.response_time_stats.count
                },
                'db_time_stats': {
                    'min': stats.db_time_stats.min,
                    'max': stats.db_time_stats.max,
                    'mean': stats.db_time_stats.mean,
                    'p50': stats.db_time_stats.p50,
                    'p90': stats.db_time_stats.p90,
                    'p95': stats.db_time_stats.p95,
                    'p99': stats.db_time_stats.p99,
                    'count': stats.db_time_stats.count
                },
                'upstream_time_stats': {
                    'min': stats.upstream_time_stats.min,
                    'max': stats.upstream_time_stats.max,
                    'mean': stats.upstream_time_stats.mean,
                    'p50': stats.upstream_time_stats.p50,
                    'p90': stats.upstream_time_stats.p90,
                    'p95': stats.upstream_time_stats.p95,
                    'p99': stats.upstream_time_stats.p99,
                    'count': stats.upstream_time_stats.count
                },
                'cache_hit_count': stats.cache_hit_count,
                'cache_miss_count': stats.cache_miss_count,
                'cache_hit_rate': stats.cache_hit_rate
            }
        return result

    def _root_causes_dict(self, root_causes: list) -> list:
        result = []
        for rc in root_causes:
            result.append({
                'category': rc.category,
                'severity': rc.severity,
                'description': rc.description,
                'evidence': rc.evidence,
                'affected_traces': rc.affected_traces
            })
        return result
