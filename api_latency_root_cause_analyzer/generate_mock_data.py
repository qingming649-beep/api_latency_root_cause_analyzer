#!/usr/bin/env python3
import json
import random
import uuid
from datetime import datetime, timedelta
from typing import List, Dict


def generate_trace_id() -> str:
    return str(uuid.uuid4())[:8]


def generate_timestamp(base_time: datetime, index: int, total: int) -> str:
    delta = timedelta(hours=index * 24 / total)
    return (base_time + delta).isoformat() + "Z"


def generate_mock_data() -> List[Dict]:
    logs = []
    base_time = datetime.now() - timedelta(days=1)
    
    apis = [
        {"path": "/api/users", "description": "用户列表接口 - 正常性能"},
        {"path": "/api/users/{id}", "description": "用户详情接口 - 正常性能"},
        {"path": "/api/orders", "description": "订单列表接口 - 数据库慢查询"},
        {"path": "/api/orders/{id}", "description": "订单详情接口 - 缓存未命中"},
        {"path": "/api/products", "description": "商品列表接口 - 上游服务慢"},
        {"path": "/api/payments", "description": "支付接口 - 高错误率"},
        {"path": "/api/search", "description": "搜索接口 - 组合问题"},
    ]
    
    total_logs = 1000
    
    for i in range(total_logs):
        api_idx = i % len(apis)
        api = apis[api_idx]
        path = api["path"]
        
        response_time = 0.1
        db_time = 0.05
        cache_hit = True
        upstream_time = 0.05
        status_code = 200
        
        if path == "/api/orders":
            if random.random() < 0.7:
                db_time = random.uniform(0.6, 1.5)
                response_time = db_time + random.uniform(0.1, 0.3)
            else:
                db_time = random.uniform(0.1, 0.3)
                response_time = db_time + random.uniform(0.1, 0.2)
            upstream_time = random.uniform(0.05, 0.1)
            cache_hit = random.random() < 0.9
        
        elif path == "/api/orders/{id}":
            cache_hit = random.random() < 0.2
            if cache_hit:
                db_time = 0.0
                response_time = random.uniform(0.05, 0.15)
            else:
                db_time = random.uniform(0.3, 0.6)
                response_time = db_time + random.uniform(0.1, 0.2)
            upstream_time = random.uniform(0.05, 0.1)
        
        elif path == "/api/products":
            upstream_time = random.uniform(0.4, 0.8)
            db_time = random.uniform(0.1, 0.2)
            response_time = upstream_time + db_time + random.uniform(0.05, 0.15)
            cache_hit = random.random() < 0.95
        
        elif path == "/api/payments":
            if random.random() < 0.3:
                status_code = random.choice([400, 401, 500, 502, 503])
                response_time = random.uniform(0.5, 2.0)
            else:
                status_code = 200
                response_time = random.uniform(0.1, 0.3)
            db_time = random.uniform(0.05, 0.15)
            upstream_time = random.uniform(0.1, 0.2)
            cache_hit = False
        
        elif path == "/api/search":
            if random.random() < 0.5:
                db_time = random.uniform(0.7, 1.2)
            else:
                db_time = random.uniform(0.2, 0.4)
            
            cache_hit = random.random() < 0.1
            
            if random.random() < 0.4:
                upstream_time = random.uniform(0.5, 1.0)
            else:
                upstream_time = random.uniform(0.1, 0.2)
            
            response_time = db_time + upstream_time + random.uniform(0.1, 0.3)
            
            if random.random() < 0.1:
                status_code = random.choice([500, 504])
        
        else:
            response_time = random.uniform(0.05, 0.2)
            db_time = random.uniform(0.02, 0.08)
            upstream_time = random.uniform(0.02, 0.05)
            cache_hit = random.random() < 0.85
        
        log = {
            "path": path,
            "status_code": status_code,
            "response_time": round(response_time, 3),
            "db_time": round(db_time, 3),
            "cache_hit": cache_hit,
            "upstream_time": round(upstream_time, 3),
            "timestamp": generate_timestamp(base_time, i, total_logs),
            "trace_id": generate_trace_id()
        }
        
        logs.append(log)
    
    return logs


def main():
    print("生成 mock 日志数据...")
    
    logs = generate_mock_data()
    
    with open("mock_api_logs.json", "w", encoding="utf-8") as f:
        json.dump(logs, f, indent=2, ensure_ascii=False)
    
    print(f"成功生成 {len(logs)} 条日志记录，保存到 mock_api_logs.json")
    
    print("\n数据概览:")
    paths = {}
    for log in logs:
        path = log["path"]
        if path not in paths:
            paths[path] = {"count": 0, "errors": 0, "slow": 0, "cache_miss": 0}
        paths[path]["count"] += 1
        if log["status_code"] >= 400:
            paths[path]["errors"] += 1
        if log["response_time"] > 1.0:
            paths[path]["slow"] += 1
        if not log["cache_hit"]:
            paths[path]["cache_miss"] += 1
    
    for path, stats in paths.items():
        error_rate = stats["errors"] / stats["count"] * 100 if stats["count"] > 0 else 0
        slow_rate = stats["slow"] / stats["count"] * 100 if stats["count"] > 0 else 0
        cache_miss_rate = stats["cache_miss"] / stats["count"] * 100 if stats["count"] > 0 else 0
        print(f"\n  {path}:")
        print(f"    请求数: {stats['count']}")
        print(f"    错误率: {error_rate:.1f}%")
        print(f"    慢接口率: {slow_rate:.1f}%")
        print(f"    缓存未命中率: {cache_miss_rate:.1f}%")


if __name__ == "__main__":
    main()
