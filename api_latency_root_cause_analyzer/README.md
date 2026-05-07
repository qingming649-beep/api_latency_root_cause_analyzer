# API 延迟根因分析工具

一个用于分析 API 接口访问日志的命令行工具，帮助识别性能瓶颈和根因。

## 当前能力

- ✅ 解析 JSON 格式的接口访问日志
- ✅ 计算响应时间、数据库耗时、上游服务耗时的分位数统计（P50/P90/P95/P99）
- ✅ 按接口分组统计性能指标
- ✅ 分析错误率和状态码分布
- ✅ 识别可能的根因：数据库慢查询、缓存未命中、上游服务慢
- ✅ 生成 Markdown 和 JSON 格式的分析报告

## 当前限制

- 只支持 JSON 格式的日志输入
- 阈值需要根据实际场景调整，默认值可能不适用于所有系统
- 根因分析基于规则，无法处理复杂的组合场景
- 没有实时监控能力，只能离线分析历史日志
- 没有可视化界面，只能通过命令行和报告查看结果

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 生成 Mock 测试日志

生成包含各种性能问题场景的模拟日志数据：

```bash
python generate_mock_data.py
```

这会生成 `mock_api_logs.json` 文件，包含 1000 条模拟日志，覆盖以下场景：
- 正常接口（/api/users, /api/users/{id}, /api/normal）
- 数据库慢查询（/api/orders）
- 缓存命中率低（/api/orders/{id}）
- 上游服务慢（/api/products）
- 高错误率（/api/payments）
- 组合问题（/api/search）

### 运行主程序

分析日志并生成报告：

```bash
# 使用默认参数
python main.py mock_api_logs.json

# 自定义输出文件名
python main.py mock_api_logs.json -o my_report

# 自定义阈值
python main.py mock_api_logs.json --slow-threshold 2.0 --db-threshold 1.0

# 只生成一种格式的报告
python main.py mock_api_logs.json --json-only
python main.py mock_api_logs.json --markdown-only

# 查看详细输出
python main.py mock_api_logs.json -v
```

运行后会生成：
- `report.json`：结构化的 JSON 报告
- `report.md`：人类可读的 Markdown 报告

### 运行验证脚本

验证统计口径和根因分析的准确性：

```bash
python verify_metrics.py
```

这会：
1. 手工复算 `test_fixed_data.json` 中的所有指标
2. 与工具计算结果逐项对比
3. 验证根因分析是否正确触发
4. 验证报告生成是否完整

**注意**：`test_fixed_data.json` 是正式的测试资产文件，不是临时文件，用于确保统计口径的准确性。

## 命令行参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `input_file` | - | 输入的 JSON 日志文件路径（必需） |
| `-o, --output` | `report` | 输出报告的基础名称 |
| `-t, --slow-threshold` | `1.0` | 慢接口响应时间阈值（秒） |
| `--db-threshold` | `0.5` | 数据库慢查询阈值（秒） |
| `--cache-threshold` | `0.7` | 缓存未命中率阈值 |
| `--upstream-threshold` | `0.3` | 上游服务慢调用阈值（秒） |
| `--json-only` | False | 只生成 JSON 报告 |
| `--markdown-only` | False | 只生成 Markdown 报告 |
| `-v, --verbose` | False | 显示详细输出 |

## 分位数算法说明

工具使用 **线性插值法** 计算分位数，与 `numpy.percentile` 的默认行为一致。

### 算法定义

对于排序后的数组 `[v₀, v₁, ..., vₙ₋₁]`，计算第 p 百分位：

1. 计算索引：`i = (n - 1) × p / 100`
2. 取整数部分：`k = floor(i)`，小数部分：`d = i - k`
3. 如果 `k + 1 >= n`，返回 `vₙ₋₁`
4. 否则返回：`vₖ + d × (vₖ₊₁ - vₖ)`

### 示例

假设响应时间数据：`[0.1, 0.15, 0.2, 0.5]`（已排序）

**计算 P50**：
- `i = (4 - 1) × 50 / 100 = 1.5`
- `k = 1`, `d = 0.5`
- 结果 = `0.15 + 0.5 × (0.2 - 0.15) = 0.175`

**计算 P90**：
- `i = (4 - 1) × 90 / 100 = 2.7`
- `k = 2`, `d = 0.7`
- 结果 = `0.2 + 0.7 × (0.5 - 0.2) = 0.41`

### 分位数含义

| 分位数 | 含义 |
|--------|------|
| P50 | 50% 的请求在该时间内完成（中位数） |
| P90 | 90% 的请求在该时间内完成，最慢的 10% 超过这个值 |
| P95 | 95% 的请求在该时间内完成，最慢的 5% 超过这个值 |
| P99 | 99% 的请求在该时间内完成，最慢的 1% 超过这个值 |

## 根因分析规则

### 数据库慢查询

**阈值**：`--db-threshold`，默认 0.5 秒

**判断规则**：
1. 计算该接口所有数据库耗时的 P90 值
2. 如果 P90 > 阈值，标记为数据库慢查询

**严重程度**：
- **高**：P99 > 阈值 × 2
- **中**：P90 > 阈值 但 P99 ≤ 阈值 × 2

**输出信息**：
- P50/P90/P99/Max 数据库耗时
- 慢查询的数量
- 受影响的 traceId 示例

### 缓存未命中

**阈值**：`--cache-threshold`，默认 0.7（70% 未命中率）

**判断规则**：
1. 计算缓存命中率 = 命中次数 / 总请求数
2. 如果命中率 < (1 - 阈值)，标记为缓存命中率低

例如，阈值 0.7 意味着：
- 未命中率 > 70% 即触发
- 等价于 命中率 < 30%

**严重程度**：
- **高**：命中率 < 0.2
- **中**：0.2 ≤ 命中率 < 0.3

**额外检测**：如果缓存未命中的响应时间显著高于缓存命中的响应时间（> 1.5 倍），会额外标记性能影响。

### 上游服务慢

**阈值**：`--upstream-threshold`，默认 0.3 秒

**判断规则**：
1. 计算该接口所有上游服务耗时的 P90 值
2. 如果 P90 > 阈值，标记为上游服务慢

**严重程度**：
- **高**：上游耗时占总响应时间比例 > 60%
- **中**：P90 > 阈值 但比例 ≤ 60%

### 组合问题

**判断规则**：
如果同一接口同时存在 2 个或以上上述问题，标记为组合问题。

**严重程度**：高

## 日志格式

输入日志需要是 JSON 数组格式，每条日志包含以下字段：

```json
[
  {
    "path": "/api/users",
    "status_code": 200,
    "response_time": 0.15,
    "db_time": 0.08,
    "cache_hit": true,
    "upstream_time": 0.04,
    "timestamp": "2026-05-03T10:00:01Z",
    "trace_id": "abc123def"
  }
]
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `path` | string | 接口路径 |
| `status_code` | int | HTTP 状态码 |
| `response_time` | float | 总响应时间（秒） |
| `db_time` | float | 数据库耗时（秒） |
| `cache_hit` | bool | 是否命中缓存 |
| `upstream_time` | float | 上游服务调用耗时（秒） |
| `timestamp` | string | ISO 格式时间戳 |
| `trace_id` | string | 追踪 ID |

## 报告格式

### JSON 报告结构

```json
{
  "metadata": {
    "generated_at": "生成时间",
    "time_range": { "start": "...", "end": "..." },
    "total_logs": 1000
  },
  "summary": { /* 摘要统计 */ },
  "overall_stats": { /* 整体分位数 */ },
  "api_stats": { /* 按接口统计 */ },
  "error_analysis": { /* 错误分析 */ },
  "root_causes": [ /* 根因列表 */ ]
}
```

### Markdown 报告内容

1. **执行摘要** - 整体性能指标、错误率、根因发现
2. **整体统计分析** - 响应时间/数据库/上游服务的分位数分布
3. **按接口统计** - 接口性能排名、详细分析
4. **错误分析** - 状态码分布、按接口错误统计
5. **根因分析** - 高/中严重程度问题的详细分析

## 测试资产

### test_fixed_data.json

这是正式的测试资产文件，包含 16 条精心设计的日志记录，用于验证统计口径的准确性。

**设计原则**：
- 数据量小到可以手工计算
- 覆盖各种边界情况
- 每个接口有明确的预期结果

**包含的测试场景**：

| 接口 | 记录数 | 场景 | 预期根因 |
|------|--------|------|----------|
| `/api/user` | 4 | 1 条错误（500），2 次缓存未命中 | 无（未达到阈值） |
| `/api/db_slow` | 3 | 数据库耗时 [0.6, 0.9, 1.2] 秒 | Database |
| `/api/cache_miss` | 4 | 命中率 25% | Cache |
| `/api/upstream_slow` | 2 | 上游耗时 [0.5, 0.6] 秒 | Upstream |
| `/api/normal` | 3 | 所有指标正常 | 无 |

**用途**：
- 验证分位数计算是否正确
- 验证根因分析规则是否正确触发
- 验证报告生成是否完整

每次修改统计或根因逻辑后，都应该运行 `python verify_metrics.py` 确保结果正确。

## 项目结构

```
api_latency_root_cause_analyzer/
├── models.py              # 数据模型定义
├── log_parser.py          # 日志解析模块
├── stats_analyzer.py      # 统计分析模块（含分位数计算）
├── root_cause_analyzer.py # 根因分析模块
├── markdown_reporter.py   # Markdown 报告生成器
├── json_reporter.py       # JSON 报告生成器
├── main.py                # 主程序入口
├── generate_mock_data.py  # Mock 数据生成工具
├── verify_metrics.py      # 统计口径验证脚本
├── test_fixed_data.json   # 固定测试数据（正式测试资产）
├── requirements.txt       # 依赖项
└── README.md              # 本文档
```
