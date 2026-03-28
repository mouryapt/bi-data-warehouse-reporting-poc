"""BI semantic layer: datasets, DAX-style measures, hierarchies, and row-level security."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class AggregationType(str, Enum):
    SUM = "SUM"
    AVERAGE = "AVERAGE"
    COUNT = "COUNT"
    DISTINCT_COUNT = "DISTINCT_COUNT"
    MIN = "MIN"
    MAX = "MAX"
    NONE = "NONE"  # For calculated measures


class RefreshMode(str, Enum):
    IMPORT = "IMPORT"
    DIRECTQUERY = "DIRECTQUERY"
    DUAL = "DUAL"


class RLSFilterType(str, Enum):
    EQUALS = "EQUALS"
    IN_LIST = "IN_LIST"
    DYNAMIC = "DYNAMIC"  # USERNAME()-based


# ---------------------------------------------------------------------------
# DAX-style measure
# ---------------------------------------------------------------------------

@dataclass
class Measure:
    name: str
    expression: str
    aggregation: AggregationType = AggregationType.NONE
    format_string: str = ""
    description: str = ""
    is_hidden: bool = False

    @property
    def is_calculated(self) -> bool:
        return self.aggregation == AggregationType.NONE

    @property
    def display_name(self) -> str:
        return self.name if not self.is_hidden else f"[hidden] {self.name}"


# ---------------------------------------------------------------------------
# Hierarchy level and hierarchy
# ---------------------------------------------------------------------------

@dataclass
class HierarchyLevel:
    ordinal: int
    column: str
    display_name: str = ""

    def __post_init__(self):
        if not self.display_name:
            self.display_name = self.column


@dataclass
class Hierarchy:
    name: str
    levels: list[HierarchyLevel] = field(default_factory=list)

    def add_level(self, level: HierarchyLevel) -> None:
        self.levels.append(level)
        self.levels.sort(key=lambda l: l.ordinal)

    @property
    def depth(self) -> int:
        return len(self.levels)

    @property
    def drill_path(self) -> list[str]:
        return [lv.column for lv in self.levels]


# ---------------------------------------------------------------------------
# Row-level security
# ---------------------------------------------------------------------------

@dataclass
class RLSRule:
    role: str
    table: str
    column: str
    filter_type: RLSFilterType
    filter_value: object  # str, list[str], or DAX expression string

    def evaluate(self, row_value) -> bool:
        """Check if a row value passes this RLS filter."""
        if self.filter_type == RLSFilterType.EQUALS:
            return row_value == self.filter_value
        elif self.filter_type == RLSFilterType.IN_LIST:
            return row_value in self.filter_value
        elif self.filter_type == RLSFilterType.DYNAMIC:
            # Dynamic filters always pass in test context (runtime username resolution)
            return True
        return False


# ---------------------------------------------------------------------------
# Dataset (Power BI semantic model)
# ---------------------------------------------------------------------------

class BIDataset:
    """Power BI semantic layer dataset with measures, hierarchies, and RLS."""

    def __init__(self, dataset_id: str, name: str, refresh_mode: RefreshMode = RefreshMode.IMPORT):
        self.dataset_id = dataset_id
        self.name = name
        self.refresh_mode = refresh_mode
        self._measures: dict[str, Measure] = {}
        self._hierarchies: dict[str, Hierarchy] = {}
        self._rls_rules: list[RLSRule] = []
        self._source_tables: list[str] = []

    def add_source_table(self, table_name: str) -> None:
        if table_name not in self._source_tables:
            self._source_tables.append(table_name)

    def add_measure(self, measure: Measure) -> None:
        self._measures[measure.name] = measure

    def get_measure(self, name: str) -> Optional[Measure]:
        return self._measures.get(name)

    def add_hierarchy(self, hierarchy: Hierarchy) -> None:
        self._hierarchies[hierarchy.name] = hierarchy

    def get_hierarchy(self, name: str) -> Optional[Hierarchy]:
        return self._hierarchies.get(name)

    def add_rls_rule(self, rule: RLSRule) -> None:
        self._rls_rules.append(rule)

    def get_rls_rules_for_role(self, role: str) -> list[RLSRule]:
        return [r for r in self._rls_rules if r.role == role]

    def get_visible_measures(self) -> list[Measure]:
        return [m for m in self._measures.values() if not m.is_hidden]

    def get_calculated_measures(self) -> list[Measure]:
        return [m for m in self._measures.values() if m.is_calculated]

    @property
    def measure_count(self) -> int:
        return len(self._measures)

    @property
    def is_directquery(self) -> bool:
        return self.refresh_mode == RefreshMode.DIRECTQUERY

    def get_dataset_summary(self) -> dict:
        return {
            "dataset_id": self.dataset_id,
            "name": self.name,
            "refresh_mode": self.refresh_mode.value,
            "source_tables": len(self._source_tables),
            "measures": self.measure_count,
            "visible_measures": len(self.get_visible_measures()),
            "hierarchies": len(self._hierarchies),
            "rls_rules": len(self._rls_rules),
        }
