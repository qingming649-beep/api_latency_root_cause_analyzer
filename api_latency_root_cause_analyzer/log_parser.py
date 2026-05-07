import json
from typing import List
from datetime import datetime
from models import ApiLog


class LogParser:
    def __init__(self):
        pass

    def parse_json_file(self, file_path: str) -> List[ApiLog]:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        logs = []
        for item in data:
            log = self._parse_item(item)
            logs.append(log)
        
        return logs

    def parse_json_string(self, json_str: str) -> List[ApiLog]:
        data = json.loads(json_str)
        logs = []
        for item in data:
            log = self._parse_item(item)
            logs.append(log)
        return logs

    def _parse_item(self, item: dict) -> ApiLog:
        timestamp_str = item.get('timestamp', '')
        if timestamp_str:
            try:
                timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            except ValueError:
                timestamp = datetime.now()
        else:
            timestamp = datetime.now()

        return ApiLog(
            path=item.get('path', '/unknown'),
            status_code=int(item.get('status_code', 500)),
            response_time=float(item.get('response_time', 0.0)),
            db_time=float(item.get('db_time', 0.0)),
            cache_hit=bool(item.get('cache_hit', False)),
            upstream_time=float(item.get('upstream_time', 0.0)),
            timestamp=timestamp,
            trace_id=item.get('trace_id', 'unknown')
        )
