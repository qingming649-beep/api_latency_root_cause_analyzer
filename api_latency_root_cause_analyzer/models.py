from dataclasses import dataclass
from typing import List, Dict, Optional
from datetime import datetime


@dataclass
class ApiLog:
    path: str
    status_code: int
    response_time: float
    db_time: float
    cache_hit: bool
    upstream_time: float
    timestamp: datetime
    trace_id: str


@dataclass
class LatencyStats:
    min: float
    max: float
    mean: float
    p50: float
    p90: float
    p95: float
    p99: float
    count: int


@dataclass
class ApiStats:
    path: str
    total_requests: int
    error_count: int
    error_rate: float
    response_time_stats: LatencyStats
    db_time_stats: LatencyStats
    upstream_time_stats: LatencyStats
    cache_hit_count: int
    cache_miss_count: int
    cache_hit_rate: float


@dataclass
class RootCause:
    category: str
    severity: str
    description: str
    evidence: Dict
    affected_traces: List[str]


@dataclass
class AnalysisReport:
    generated_at: datetime
    total_logs: int
    time_range_start: datetime
    time_range_end: datetime
    overall_stats: Dict[str, LatencyStats]
    api_stats: Dict[str, ApiStats]
    error_analysis: Dict
    root_causes: List[RootCause]
