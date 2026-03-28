"""Tests for BI semantic layer: datasets, measures, hierarchies, and RLS."""
import pytest
from modelling.semantic_layer import (
    AggregationType,
    BIDataset,
    Hierarchy,
    HierarchyLevel,
    Measure,
    RefreshMode,
    RLSFilterType,
    RLSRule,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def dataset():
    return BIDataset("DS-001", "Sales Analytics", RefreshMode.IMPORT)


@pytest.fixture
def revenue_measure():
    return Measure("Total Revenue", "[Sales].[Amount]", AggregationType.SUM,
                   format_string="£#,##0", description="Total sales revenue")


@pytest.fixture
def ytd_measure():
    return Measure("YTD Revenue", "TOTALYTD(SUM([Amount]), Dates[Date])",
                   AggregationType.NONE, format_string="£#,##0")


@pytest.fixture
def hidden_measure():
    return Measure("_Base Amount", "SUM([Amount])", AggregationType.SUM, is_hidden=True)


@pytest.fixture
def date_hierarchy():
    h = Hierarchy("Date Hierarchy")
    h.add_level(HierarchyLevel(3, "Month", "Month"))
    h.add_level(HierarchyLevel(1, "Year", "Year"))
    h.add_level(HierarchyLevel(2, "Quarter", "Quarter"))
    return h


@pytest.fixture
def region_rls():
    return RLSRule("REGIONAL_ANALYST", "DIM_REGION", "Region",
                   RLSFilterType.IN_LIST, ["North", "South"])


# ---------------------------------------------------------------------------
# Measure tests
# ---------------------------------------------------------------------------

def test_measure_sum_is_not_calculated(revenue_measure):
    assert not revenue_measure.is_calculated


def test_measure_none_aggregation_is_calculated(ytd_measure):
    assert ytd_measure.is_calculated


def test_measure_display_name_visible(revenue_measure):
    assert revenue_measure.display_name == "Total Revenue"


def test_measure_display_name_hidden(hidden_measure):
    assert "[hidden]" in hidden_measure.display_name


# ---------------------------------------------------------------------------
# HierarchyLevel tests
# ---------------------------------------------------------------------------

def test_hierarchy_level_display_name_defaults_to_column():
    level = HierarchyLevel(1, "Year")
    assert level.display_name == "Year"


def test_hierarchy_level_explicit_display_name():
    level = HierarchyLevel(1, "FISCAL_YEAR", "Fiscal Year")
    assert level.display_name == "Fiscal Year"


# ---------------------------------------------------------------------------
# Hierarchy tests
# ---------------------------------------------------------------------------

def test_hierarchy_levels_sorted_by_ordinal(date_hierarchy):
    path = date_hierarchy.drill_path
    assert path == ["Year", "Quarter", "Month"]


def test_hierarchy_depth(date_hierarchy):
    assert date_hierarchy.depth == 3


def test_hierarchy_add_level():
    h = Hierarchy("Geo")
    h.add_level(HierarchyLevel(1, "Country"))
    h.add_level(HierarchyLevel(2, "Region"))
    assert h.depth == 2


# ---------------------------------------------------------------------------
# RLSRule tests
# ---------------------------------------------------------------------------

def test_rls_in_list_passes_valid_value(region_rls):
    assert region_rls.evaluate("North")


def test_rls_in_list_fails_invalid_value(region_rls):
    assert not region_rls.evaluate("East")


def test_rls_equals_passes():
    rule = RLSRule("ADMIN", "DIM_DEPARTMENT", "Dept", RLSFilterType.EQUALS, "Finance")
    assert rule.evaluate("Finance")


def test_rls_equals_fails():
    rule = RLSRule("ADMIN", "DIM_DEPARTMENT", "Dept", RLSFilterType.EQUALS, "Finance")
    assert not rule.evaluate("IT")


def test_rls_dynamic_always_passes():
    rule = RLSRule("USER_ROLE", "DIM_USER", "Username",
                   RLSFilterType.DYNAMIC, "USERNAME()")
    assert rule.evaluate("any_value")


# ---------------------------------------------------------------------------
# BIDataset tests
# ---------------------------------------------------------------------------

def test_dataset_add_and_get_measure(dataset, revenue_measure):
    dataset.add_measure(revenue_measure)
    assert dataset.get_measure("Total Revenue") is not None


def test_dataset_get_unknown_measure_returns_none(dataset):
    assert dataset.get_measure("Unknown") is None


def test_dataset_add_source_table(dataset):
    dataset.add_source_table("FACT_SALES")
    dataset.add_source_table("DIM_DATE")
    assert dataset.get_dataset_summary()["source_tables"] == 2


def test_dataset_no_duplicate_source_tables(dataset):
    dataset.add_source_table("FACT_SALES")
    dataset.add_source_table("FACT_SALES")
    assert dataset.get_dataset_summary()["source_tables"] == 1


def test_dataset_measure_count(dataset, revenue_measure, ytd_measure):
    dataset.add_measure(revenue_measure)
    dataset.add_measure(ytd_measure)
    assert dataset.measure_count == 2


def test_dataset_visible_measures_excludes_hidden(dataset, revenue_measure, hidden_measure):
    dataset.add_measure(revenue_measure)
    dataset.add_measure(hidden_measure)
    visible = dataset.get_visible_measures()
    assert len(visible) == 1
    assert visible[0].name == "Total Revenue"


def test_dataset_calculated_measures(dataset, ytd_measure, revenue_measure):
    dataset.add_measure(ytd_measure)
    dataset.add_measure(revenue_measure)
    calculated = dataset.get_calculated_measures()
    assert len(calculated) == 1
    assert calculated[0].name == "YTD Revenue"


def test_dataset_add_and_get_hierarchy(dataset, date_hierarchy):
    dataset.add_hierarchy(date_hierarchy)
    assert dataset.get_hierarchy("Date Hierarchy") is not None


def test_dataset_get_unknown_hierarchy_returns_none(dataset):
    assert dataset.get_hierarchy("Nonexistent") is None


def test_dataset_add_rls_and_get_by_role(dataset, region_rls):
    dataset.add_rls_rule(region_rls)
    rules = dataset.get_rls_rules_for_role("REGIONAL_ANALYST")
    assert len(rules) == 1


def test_dataset_rls_empty_for_unknown_role(dataset, region_rls):
    dataset.add_rls_rule(region_rls)
    assert dataset.get_rls_rules_for_role("UNKNOWN_ROLE") == []


def test_dataset_is_directquery_false_for_import(dataset):
    assert not dataset.is_directquery


def test_dataset_is_directquery_true():
    ds = BIDataset("DS-002", "DQ Dataset", RefreshMode.DIRECTQUERY)
    assert ds.is_directquery


def test_dataset_summary(dataset, revenue_measure, date_hierarchy, region_rls):
    dataset.add_measure(revenue_measure)
    dataset.add_hierarchy(date_hierarchy)
    dataset.add_rls_rule(region_rls)
    dataset.add_source_table("FACT_SALES")
    summary = dataset.get_dataset_summary()
    assert summary["measures"] == 1
    assert summary["hierarchies"] == 1
    assert summary["rls_rules"] == 1
    assert summary["source_tables"] == 1
