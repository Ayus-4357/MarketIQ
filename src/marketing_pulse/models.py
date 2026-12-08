"""Shared data structures for ETL validation, quarantine, and run summaries."""

from dataclasses import dataclass
import json
from typing import Any


@dataclass(frozen=True)
class DataQualityIssue:
    """Represents a row-level validation error or deduplication warning."""

    source_name: str
    record_identifier: str
    issue_type: str
    severity: str  # 'ERROR' or 'WARNING'
    field_name: str
    issue_detail: str
    raw_payload_snippet: str


def build_dq_issue(
    *,
    source_name: str,
    record_identifier: str,
    issue_type: str,
    severity: str,
    field_name: str,
    issue_detail: str,
    row_dict: dict[str, Any],
) -> DataQualityIssue:
    """Create a DataQualityIssue with a bounded JSON snippet for audit logging."""
    clean_payload = {k: v for k, v in row_dict.items() if k != "_source_row"}
    snippet = json.dumps(clean_payload, default=str)[:500]
    return DataQualityIssue(
        source_name=source_name,
        record_identifier=record_identifier[:120],
        issue_type=issue_type,
        severity=severity,
        field_name=field_name,
        issue_detail=issue_detail[:500],
        raw_payload_snippet=snippet,
    )
