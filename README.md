# BI Data Warehouse Reporting POC

Data Warehouse Engineer POC demonstrating BI semantic layer design with DAX-style measures, KPI hierarchies and row-level security, query optimisation with aggregation strategies and performance tracking, and data quality governance framework — built for enterprise Power BI and data warehouse reporting delivery.

## Architecture

```
BI Data Warehouse Reporting POC
├── modelling/semantic_layer.py  ← BI Semantic Layer Design
│   ├── Measure                   ← DAX-style measure with aggregation type, format, hidden flag
│   ├── HierarchyLevel            ← Ordinal-sorted drill-down level
│   ├── Hierarchy                 ← Drill-path hierarchy (sorted by ordinal)
│   ├── RLSRule                   ← Row-level security: EQUALS / IN_LIST / DYNAMIC filter
│   └── BIDataset                 ← Semantic model: measures, hierarchies, RLS, source tables, refresh mode
└── warehouse/query_optimizer.py ← Query Optimisation & Data Quality
    ├── QueryPlan                  ← Query plan with optimisation strategies (COLUMNSTORE / MATERIALIZED_VIEW / AGGREGATION_TABLE)
    ├── QueryResult                ← Execution result: status, latency, cache flag, is_fast (<3s)
    ├── AggregationTable           ← Pre-aggregated table with granularity/measure columns
    ├── DataQualityRule            ← NULL_CHECK / RANGE_CHECK / COMPLETENESS / FRESHNESS rules
    ├── DataQualityViolation       ← Rule violation with message
    └── QueryOptimizer             ← Registry: plans, results, aggregation tables, quality rules, performance summary
```

## Modules

### `modelling/semantic_layer.py`
Power BI semantic layer modelling:
- `Measure` — DAX-style measure with aggregation type (SUM/AVG/COUNT/DISTINCT_COUNT/NONE for calculated), format string, hidden flag, and `is_calculated` property
- `Hierarchy` — drill-path hierarchy with ordinal-sorted `HierarchyLevel` objects; `drill_path` returns columns in drill order
- `RLSRule` — row-level security filters: EQUALS (exact match), IN_LIST (membership check), DYNAMIC (USERNAME()-based, always passes in test context)
- `BIDataset` — Power BI semantic model: add/get measures, hierarchies, RLS rules, and source tables; `get_visible_measures()` filters hidden measures; `get_calculated_measures()` returns DAX expressions; DirectQuery vs Import mode detection; dataset summary reporting

### `warehouse/query_optimizer.py`
Query optimisation and governance:
- `QueryPlan` — query with estimated cost and optimisation strategies (COLUMNSTORE_INDEX, MATERIALIZED_VIEW, AGGREGATION_TABLE, PARTITION_PRUNING, QUERY_CACHE); deduplication on apply
- `QueryResult` — result tracking: COMPLETED/FAILED/CACHED status, `is_fast` (<3000ms), `is_successful`
- `AggregationTable` — pre-aggregated summary table with granularity columns, measure columns, and refresh interval
- `DataQualityRule` — configurable data quality checks: NULL_CHECK (None detection), RANGE_CHECK (min/max bounds), COMPLETENESS (percentage threshold), FRESHNESS (max age in hours); returns `DataQualityViolation` on failure
- `QueryOptimizer` — warehouse registry: register plans and results, track slow/failed/cached queries, register aggregation tables, run quality checks, generate performance summary with avg execution time

## Running Tests

```bash
python -m pytest tests/ -v
```

**58 tests | 2 modules | 100% passing**

Test coverage:
- `test_semantic_layer.py` — 28 tests: Measure calculated/aggregation/hidden flags, HierarchyLevel display names, Hierarchy ordinal sorting and drill path, RLSRule EQUALS/IN_LIST/DYNAMIC evaluation, BIDataset measure/hierarchy/RLS/source-table management, visible/calculated measure filtering, DirectQuery mode detection, summary reporting
- `test_query_optimizer.py` — 30 tests: QueryPlan optimisation application and deduplication, QueryResult fast/slow/failed/cached classification, AggregationTable column count, DataQualityRule NULL/RANGE/COMPLETENESS/FRESHNESS evaluation, QueryOptimizer plan/result registration, slow/failed/cached query filtering, quality rule execution, performance summary
