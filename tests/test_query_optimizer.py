"""Tests for query optimisation, aggregation strategies, and data quality governance."""
import pytest
from warehouse.query_optimizer import (
    AggregationTable,
    DataQualityRule,
    DataQualityRuleType,
    OptimisationStrategy,
    QueryOptimizer,
    QueryPlan,
    QueryResult,
    QueryStatus,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def optimizer():
    return QueryOptimizer("SALES_DWH")


@pytest.fixture
def plan1():
    return QueryPlan("Q-001", "SELECT SUM(amount) FROM FACT_SALES GROUP BY region",
                     estimated_rows=50000, estimated_cost=1.5)


@pytest.fixture
def fast_result():
    return QueryResult("Q-001", QueryStatus.COMPLETED, execution_ms=500.0, rows_returned=10)


@pytest.fixture
def slow_result():
    return QueryResult("Q-002", QueryStatus.COMPLETED, execution_ms=8000.0, rows_returned=5000)


@pytest.fixture
def failed_result():
    return QueryResult("Q-003", QueryStatus.FAILED, error_message="Timeout after 30s")


@pytest.fixture
def cached_result():
    return QueryResult("Q-004", QueryStatus.CACHED, execution_ms=50.0, rows_returned=10,
                       from_cache=True)


@pytest.fixture
def agg_table():
    return AggregationTable(
        "AGG_SALES_MONTHLY", "FACT_SALES",
        granularity_columns=["year", "month", "region"],
        measure_columns=["total_revenue", "order_count"],
        refresh_interval_minutes=60,
    )


# ---------------------------------------------------------------------------
# QueryPlan tests
# ---------------------------------------------------------------------------

def test_plan_not_optimised_by_default(plan1):
    assert not plan1.is_optimised


def test_plan_apply_optimisation(plan1):
    plan1.apply_optimisation(OptimisationStrategy.COLUMNSTORE_INDEX)
    assert plan1.is_optimised
    assert OptimisationStrategy.COLUMNSTORE_INDEX in plan1.optimisations_applied


def test_plan_no_duplicate_optimisations(plan1):
    plan1.apply_optimisation(OptimisationStrategy.COLUMNSTORE_INDEX)
    plan1.apply_optimisation(OptimisationStrategy.COLUMNSTORE_INDEX)
    assert plan1.optimisations_applied.count(OptimisationStrategy.COLUMNSTORE_INDEX) == 1


def test_plan_multiple_optimisations(plan1):
    plan1.apply_optimisation(OptimisationStrategy.COLUMNSTORE_INDEX)
    plan1.apply_optimisation(OptimisationStrategy.AGGREGATION_TABLE)
    assert len(plan1.optimisations_applied) == 2


# ---------------------------------------------------------------------------
# QueryResult tests
# ---------------------------------------------------------------------------

def test_fast_result_is_successful(fast_result):
    assert fast_result.is_successful


def test_fast_result_is_fast(fast_result):
    assert fast_result.is_fast


def test_slow_result_is_not_fast(slow_result):
    assert not slow_result.is_fast


def test_failed_result_is_not_successful(failed_result):
    assert not failed_result.is_successful


def test_cached_result_is_successful(cached_result):
    assert cached_result.is_successful


# ---------------------------------------------------------------------------
# AggregationTable tests
# ---------------------------------------------------------------------------

def test_agg_table_column_count(agg_table):
    assert agg_table.column_count == 5  # 3 granularity + 2 measure


# ---------------------------------------------------------------------------
# DataQualityRule — NULL_CHECK
# ---------------------------------------------------------------------------

def test_null_check_passes_with_value():
    rule = DataQualityRule("R-001", DataQualityRuleType.NULL_CHECK, "FACT_SALES", "amount")
    assert rule.evaluate(100) is None


def test_null_check_fails_with_none():
    rule = DataQualityRule("R-001", DataQualityRuleType.NULL_CHECK, "FACT_SALES", "amount")
    violation = rule.evaluate(None)
    assert violation is not None
    assert "NULL" in violation.message


# ---------------------------------------------------------------------------
# DataQualityRule — RANGE_CHECK
# ---------------------------------------------------------------------------

def test_range_check_passes():
    rule = DataQualityRule("R-002", DataQualityRuleType.RANGE_CHECK, "FACT_SALES", "amount",
                           params={"min": 0, "max": 1000000})
    assert rule.evaluate(500) is None


def test_range_check_fails_below_min():
    rule = DataQualityRule("R-002", DataQualityRuleType.RANGE_CHECK, "FACT_SALES", "amount",
                           params={"min": 0, "max": 1000000})
    violation = rule.evaluate(-10)
    assert violation is not None


def test_range_check_fails_above_max():
    rule = DataQualityRule("R-002", DataQualityRuleType.RANGE_CHECK, "FACT_SALES", "amount",
                           params={"min": 0, "max": 1000000})
    violation = rule.evaluate(2000000)
    assert violation is not None


# ---------------------------------------------------------------------------
# DataQualityRule — COMPLETENESS
# ---------------------------------------------------------------------------

def test_completeness_passes_above_threshold():
    rule = DataQualityRule("R-003", DataQualityRuleType.COMPLETENESS, "DIM_CUSTOMER", "email",
                           params={"threshold_pct": 95.0})
    assert rule.evaluate(98.0) is None


def test_completeness_fails_below_threshold():
    rule = DataQualityRule("R-003", DataQualityRuleType.COMPLETENESS, "DIM_CUSTOMER", "email",
                           params={"threshold_pct": 95.0})
    violation = rule.evaluate(80.0)
    assert violation is not None


# ---------------------------------------------------------------------------
# DataQualityRule — FRESHNESS
# ---------------------------------------------------------------------------

def test_freshness_passes():
    rule = DataQualityRule("R-004", DataQualityRuleType.FRESHNESS, "FACT_SALES", "loaded_at",
                           params={"max_age_hours": 24})
    assert rule.evaluate(12) is None


def test_freshness_fails_stale():
    rule = DataQualityRule("R-004", DataQualityRuleType.FRESHNESS, "FACT_SALES", "loaded_at",
                           params={"max_age_hours": 24})
    violation = rule.evaluate(48)
    assert violation is not None


# ---------------------------------------------------------------------------
# QueryOptimizer tests
# ---------------------------------------------------------------------------

def test_optimizer_register_and_get_plan(optimizer, plan1):
    optimizer.register_query_plan(plan1)
    assert optimizer.get_query_plan("Q-001") is not None


def test_optimizer_get_unknown_plan_returns_none(optimizer):
    assert optimizer.get_query_plan("UNKNOWN") is None


def test_optimizer_record_and_get_result(optimizer, fast_result):
    optimizer.record_result(fast_result)
    assert optimizer.get_result("Q-001") is not None


def test_optimizer_slow_queries(optimizer, fast_result, slow_result):
    optimizer.record_result(fast_result)
    optimizer.record_result(slow_result)
    slow = optimizer.get_slow_queries()
    assert len(slow) == 1
    assert slow[0].query_id == "Q-002"


def test_optimizer_failed_queries(optimizer, fast_result, failed_result):
    optimizer.record_result(fast_result)
    optimizer.record_result(failed_result)
    assert len(optimizer.get_failed_queries()) == 1


def test_optimizer_cached_queries(optimizer, fast_result, cached_result):
    optimizer.record_result(fast_result)
    optimizer.record_result(cached_result)
    assert len(optimizer.get_cached_queries()) == 1


def test_optimizer_register_aggregation_table(optimizer, agg_table):
    optimizer.register_aggregation_table(agg_table)
    assert optimizer.get_aggregation_table("AGG_SALES_MONTHLY") is not None


def test_optimizer_run_quality_check_passes(optimizer):
    rule = DataQualityRule("R-001", DataQualityRuleType.NULL_CHECK, "FACT_SALES", "amount")
    optimizer.add_quality_rule(rule)
    assert optimizer.run_quality_check("R-001", 500) is None


def test_optimizer_run_quality_check_fails(optimizer):
    rule = DataQualityRule("R-001", DataQualityRuleType.NULL_CHECK, "FACT_SALES", "amount")
    optimizer.add_quality_rule(rule)
    assert optimizer.run_quality_check("R-001", None) is not None


def test_optimizer_run_quality_check_unknown_rule(optimizer):
    assert optimizer.run_quality_check("UNKNOWN_RULE", 100) is None


def test_optimizer_performance_summary(optimizer, fast_result, slow_result, cached_result,
                                        agg_table):
    optimizer.record_result(fast_result)
    optimizer.record_result(slow_result)
    optimizer.record_result(cached_result)
    optimizer.register_aggregation_table(agg_table)
    summary = optimizer.get_performance_summary()
    assert summary["total_queries"] == 3
    assert summary["completed"] == 2
    assert summary["cached"] == 1
    assert summary["slow_queries"] == 1
    assert summary["aggregation_tables"] == 1
