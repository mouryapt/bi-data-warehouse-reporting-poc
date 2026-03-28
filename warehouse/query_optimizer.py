"""Query optimisation: aggregation strategies, performance tracking, and data quality governance."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class OptimisationStrategy(str, Enum):
    COLUMNSTORE_INDEX = "COLUMNSTORE_INDEX"
    MATERIALIZED_VIEW = "MATERIALIZED_VIEW"
    AGGREGATION_TABLE = "AGGREGATION_TABLE"
    PARTITION_PRUNING = "PARTITION_PRUNING"
    QUERY_CACHE = "QUERY_CACHE"


class QueryStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CACHED = "CACHED"


class DataQualityRuleType(str, Enum):
    NULL_CHECK = "NULL_CHECK"
    RANGE_CHECK = "RANGE_CHECK"
    REFERENTIAL_INTEGRITY = "REFERENTIAL_INTEGRITY"
    FRESHNESS = "FRESHNESS"
    COMPLETENESS = "COMPLETENESS"


# ---------------------------------------------------------------------------
# Query plan
# ---------------------------------------------------------------------------

@dataclass
class QueryPlan:
    query_id: str
    sql: str
    estimated_rows: int = 0
    estimated_cost: float = 0.0
    optimisations_applied: list[OptimisationStrategy] = field(default_factory=list)

    def apply_optimisation(self, strategy: OptimisationStrategy) -> None:
        if strategy not in self.optimisations_applied:
            self.optimisations_applied.append(strategy)

    @property
    def is_optimised(self) -> bool:
        return len(self.optimisations_applied) > 0


# ---------------------------------------------------------------------------
# Query execution result
# ---------------------------------------------------------------------------

@dataclass
class QueryResult:
    query_id: str
    status: QueryStatus
    execution_ms: float = 0.0
    rows_returned: int = 0
    error_message: str = ""
    from_cache: bool = False

    @property
    def is_successful(self) -> bool:
        return self.status in (QueryStatus.COMPLETED, QueryStatus.CACHED)

    @property
    def is_fast(self) -> bool:
        """Under 3 seconds is considered fast."""
        return self.execution_ms < 3000


# ---------------------------------------------------------------------------
# Aggregation table
# ---------------------------------------------------------------------------

@dataclass
class AggregationTable:
    table_name: str
    source_table: str
    granularity_columns: list[str]
    measure_columns: list[str]
    refresh_interval_minutes: int = 60

    @property
    def column_count(self) -> int:
        return len(self.granularity_columns) + len(self.measure_columns)


# ---------------------------------------------------------------------------
# Data quality rule
# ---------------------------------------------------------------------------

@dataclass
class DataQualityRule:
    rule_id: str
    rule_type: DataQualityRuleType
    table: str
    column: str
    params: dict = field(default_factory=dict)

    def evaluate(self, value) -> "DataQualityViolation | None":
        violation = False
        message = ""

        if self.rule_type == DataQualityRuleType.NULL_CHECK:
            violation = value is None
            message = f"NULL value in {self.table}.{self.column}"

        elif self.rule_type == DataQualityRuleType.RANGE_CHECK:
            min_val = self.params.get("min")
            max_val = self.params.get("max")
            if min_val is not None and value < min_val:
                violation = True
                message = f"{self.table}.{self.column}={value} below min {min_val}"
            elif max_val is not None and value > max_val:
                violation = True
                message = f"{self.table}.{self.column}={value} above max {max_val}"

        elif self.rule_type == DataQualityRuleType.COMPLETENESS:
            threshold = self.params.get("threshold_pct", 100.0)
            # value is completeness percentage
            violation = value < threshold
            message = f"{self.table}.{self.column} completeness {value}% below threshold {threshold}%"

        elif self.rule_type == DataQualityRuleType.FRESHNESS:
            max_age_hours = self.params.get("max_age_hours", 24)
            violation = value > max_age_hours
            message = f"{self.table}.{self.column} data age {value}h exceeds {max_age_hours}h"

        if violation:
            return DataQualityViolation(self.rule_id, self.table, self.column, message)
        return None


@dataclass
class DataQualityViolation:
    rule_id: str
    table: str
    column: str
    message: str


# ---------------------------------------------------------------------------
# Query optimizer
# ---------------------------------------------------------------------------

class QueryOptimizer:
    """Manages query plans, optimisation strategies, and performance tracking."""

    def __init__(self, warehouse_name: str):
        self.warehouse_name = warehouse_name
        self._query_plans: dict[str, QueryPlan] = {}
        self._results: dict[str, QueryResult] = {}
        self._aggregation_tables: dict[str, AggregationTable] = {}
        self._quality_rules: dict[str, DataQualityRule] = {}

    def register_query_plan(self, plan: QueryPlan) -> None:
        self._query_plans[plan.query_id] = plan

    def get_query_plan(self, query_id: str) -> Optional[QueryPlan]:
        return self._query_plans.get(query_id)

    def record_result(self, result: QueryResult) -> None:
        self._results[result.query_id] = result

    def get_result(self, query_id: str) -> Optional[QueryResult]:
        return self._results.get(query_id)

    def register_aggregation_table(self, agg: AggregationTable) -> None:
        self._aggregation_tables[agg.table_name] = agg

    def get_aggregation_table(self, name: str) -> Optional[AggregationTable]:
        return self._aggregation_tables.get(name)

    def add_quality_rule(self, rule: DataQualityRule) -> None:
        self._quality_rules[rule.rule_id] = rule

    def run_quality_check(self, rule_id: str, value) -> Optional[DataQualityViolation]:
        rule = self._quality_rules.get(rule_id)
        if rule is None:
            return None
        return rule.evaluate(value)

    def get_slow_queries(self, threshold_ms: float = 3000.0) -> list[QueryResult]:
        return [r for r in self._results.values()
                if r.is_successful and r.execution_ms >= threshold_ms]

    def get_failed_queries(self) -> list[QueryResult]:
        return [r for r in self._results.values() if r.status == QueryStatus.FAILED]

    def get_cached_queries(self) -> list[QueryResult]:
        return [r for r in self._results.values() if r.from_cache]

    def get_performance_summary(self) -> dict:
        completed = [r for r in self._results.values() if r.status == QueryStatus.COMPLETED]
        avg_ms = (sum(r.execution_ms for r in completed) / len(completed)) if completed else 0.0

        return {
            "warehouse": self.warehouse_name,
            "total_queries": len(self._results),
            "completed": len(completed),
            "failed": len(self.get_failed_queries()),
            "cached": len(self.get_cached_queries()),
            "slow_queries": len(self.get_slow_queries()),
            "avg_execution_ms": round(avg_ms, 2),
            "aggregation_tables": len(self._aggregation_tables),
            "quality_rules": len(self._quality_rules),
        }
