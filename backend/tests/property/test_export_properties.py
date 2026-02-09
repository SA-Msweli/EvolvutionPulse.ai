"""Property-based tests for plan export service

This module contains property-based tests that validate universal correctness
properties of the plan export system across many generated inputs.

These tests validate that exported plans maintain data integrity and format
correctness across all supported export formats (PDF, JSON, CSV).

Validates:
- Property 6: Export Format Integrity (Requirements 10.1, 10.2, 10.3, 10.4)
"""

import pytest
import json
import csv
from io import StringIO
from hypothesis import given, strategies as st, settings, HealthCheck
from uuid import uuid4

from app.services.export_service import ExportService


# Strategy for generating valid plan titles
valid_plan_title_strategy = st.text(
    alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -",
    min_size=3,
    max_size=50,
).filter(lambda x: len(x.strip()) >= 3)

# Strategy for generating valid descriptions
valid_description_strategy = st.one_of(
    st.just(""),
    st.text(
        alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -.,",
        min_size=1,
        max_size=200,
    ),
)

# Strategy for generating valid difficulty levels
valid_difficulty_strategy = st.sampled_from(["easy", "medium", "hard"])

# Strategy for generating valid statuses
valid_status_strategy = st.sampled_from(["draft", "active", "completed", "abandoned"])

# Strategy for generating valid durations
valid_duration_strategy = st.integers(min_value=1, max_value=365)

# Strategy for generating task lists
valid_task_strategy = st.lists(
    st.fixed_dictionaries({
        "title": st.text(min_size=1, max_size=50),
        "description": st.text(max_size=100),
        "duration_days": st.integers(min_value=1, max_value=30),
        "priority": st.sampled_from(["low", "medium", "high"]),
        "status": st.sampled_from(["pending", "in_progress", "completed"]),
        "dependencies": st.lists(st.text(min_size=1, max_size=20), max_size=3),
    }),
    max_size=5,
)

# Strategy for generating milestone lists
valid_milestone_strategy = st.lists(
    st.fixed_dictionaries({
        "title": st.text(min_size=1, max_size=50),
        "description": st.text(max_size=100),
        "target_date": st.text(min_size=1, max_size=30),
        "status": st.sampled_from(["pending", "completed"]),
    }),
    max_size=3,
)

# Strategy for generating valid plans
valid_plan_strategy = st.fixed_dictionaries({
    "id": st.just(str(uuid4())),
    "title": valid_plan_title_strategy,
    "description": valid_description_strategy,
    "status": valid_status_strategy,
    "difficulty_level": valid_difficulty_strategy,
    "estimated_duration_days": valid_duration_strategy,
    "version": st.integers(min_value=1, max_value=10),
    "tasks": valid_task_strategy,
    "milestones": valid_milestone_strategy,
})


@pytest.fixture(scope="session")
def export_service():
    """Create an export service instance"""
    return ExportService()


class TestExportFormatIntegrity:
    """Property 6: Export Format Integrity - Validates: Requirements 10.1, 10.2, 10.3, 10.4"""

    @given(plan=valid_plan_strategy)
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    def test_json_export_is_valid_json(self, plan, export_service):
        """Property: JSON export produces valid, parseable JSON
        
        **Validates: Requirements 10.2, 10.4**
        
        For any plan, exporting to JSON should produce valid JSON that can
        be parsed back into a dictionary.
        """
        json_str = export_service.export_to_json(plan)
        
        # Requirement 10.2: Should be valid JSON
        assert isinstance(json_str, str)
        assert len(json_str) > 0
        
        # Requirement 10.4: Should be parseable
        parsed = json.loads(json_str)
        assert isinstance(parsed, dict)
        
        # Should have export metadata
        assert "export_metadata" in parsed
        assert parsed["export_metadata"]["format"] == "json"
        
        # Should have plan data
        assert "plan" in parsed
        assert parsed["plan"]["id"] == plan["id"]

    @given(plan=valid_plan_strategy)
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    def test_json_export_preserves_all_fields(self, plan, export_service):
        """Property: JSON export preserves all plan fields
        
        **Validates: Requirements 10.4, 10.5**
        
        For any plan, all fields should be present in the JSON export.
        """
        json_str = export_service.export_to_json(plan)
        parsed = json.loads(json_str)
        exported_plan = parsed["plan"]
        
        # Requirement 10.4: All fields preserved
        assert exported_plan["id"] == plan["id"]
        assert exported_plan["title"] == plan["title"]
        assert exported_plan["description"] == plan["description"]
        assert exported_plan["status"] == plan["status"]
        assert exported_plan["difficulty_level"] == plan["difficulty_level"]
        assert exported_plan["estimated_duration_days"] == plan["estimated_duration_days"]
        assert exported_plan["version"] == plan["version"]
        
        # Requirement 10.5: Structure preserved
        assert "tasks" in exported_plan
        assert "milestones" in exported_plan

    @given(plan=valid_plan_strategy)
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    def test_csv_export_is_valid_csv(self, plan, export_service):
        """Property: CSV export produces valid, parseable CSV
        
        **Validates: Requirements 10.3, 10.4**
        
        For any plan, exporting to CSV should produce valid CSV that can
        be parsed back.
        """
        csv_str = export_service.export_to_csv(plan)
        
        # Requirement 10.3: Should be valid CSV
        assert isinstance(csv_str, str)
        assert len(csv_str) > 0
        
        # Requirement 10.4: Should be parseable
        csv_file = StringIO(csv_str)
        reader = csv.reader(csv_file)
        rows = list(reader)
        
        assert len(rows) > 0
        
        # Should have plan metadata
        assert any("PLAN EXPORT" in row for row in rows)
        
        # Should have tasks section
        assert any("TASKS" in row for row in rows)
        
        # Should have milestones section
        assert any("MILESTONES" in row for row in rows)

    @given(plan=valid_plan_strategy)
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    def test_csv_export_includes_plan_metadata(self, plan, export_service):
        """Property: CSV export includes all plan metadata
        
        **Validates: Requirements 10.4, 10.5**
        
        For any plan, the CSV export should include all plan metadata.
        """
        csv_str = export_service.export_to_csv(plan)
        
        # Requirement 10.4: Metadata included
        assert plan["id"] in csv_str
        assert plan["title"] in csv_str
        assert plan["status"] in csv_str
        assert plan["difficulty_level"] in csv_str
        assert str(plan["estimated_duration_days"]) in csv_str

    @given(plan=valid_plan_strategy)
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    def test_pdf_export_produces_bytes(self, plan, export_service):
        """Property: PDF export produces valid PDF bytes
        
        **Validates: Requirements 10.1, 10.4**
        
        For any plan, exporting to PDF should produce valid PDF bytes.
        """
        pdf_bytes = export_service.export_to_pdf(plan)
        
        # Requirement 10.1: Should be bytes
        assert isinstance(pdf_bytes, bytes)
        assert len(pdf_bytes) > 0
        
        # Requirement 10.4: Should be valid PDF (starts with PDF header)
        assert pdf_bytes.startswith(b"%PDF")

    @given(plan=valid_plan_strategy)
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    def test_export_format_dispatch(self, plan, export_service):
        """Property: Export format dispatch works for all formats
        
        **Validates: Requirements 10.1, 10.2, 10.3**
        
        For any plan, the export_plan method should correctly dispatch to
        the appropriate format handler.
        """
        # Test JSON
        json_result = export_service.export_plan(plan, "json")
        assert isinstance(json_result, str)
        assert len(json_result) > 0
        
        # Test CSV
        csv_result = export_service.export_plan(plan, "csv")
        assert isinstance(csv_result, str)
        assert len(csv_result) > 0
        
        # Test PDF
        pdf_result = export_service.export_plan(plan, "pdf")
        assert isinstance(pdf_result, bytes)
        assert len(pdf_result) > 0

    @given(plan=valid_plan_strategy)
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    def test_export_format_case_insensitive(self, plan, export_service):
        """Property: Export format is case-insensitive
        
        **Validates: Requirements 10.1, 10.2, 10.3**
        
        For any plan, the export format should be case-insensitive.
        """
        # Test lowercase
        json_lower = export_service.export_plan(plan, "json")
        json_upper = export_service.export_plan(plan, "JSON")
        json_mixed = export_service.export_plan(plan, "Json")
        
        # All should produce valid JSON
        assert json.loads(json_lower) is not None
        assert json.loads(json_upper) is not None
        assert json.loads(json_mixed) is not None

    @given(plan=valid_plan_strategy)
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    def test_export_filename_generation(self, plan, export_service):
        """Property: Export filename generation works for all formats
        
        **Validates: Requirements 10.1, 10.2, 10.3**
        
        For any plan, the filename generation should produce valid filenames
        for all formats.
        """
        # Test JSON filename
        json_filename = export_service.get_export_filename(plan, "json")
        assert json_filename.endswith(".json")
        assert len(json_filename) > 5
        
        # Test CSV filename
        csv_filename = export_service.get_export_filename(plan, "csv")
        assert csv_filename.endswith(".csv")
        assert len(csv_filename) > 4
        
        # Test PDF filename
        pdf_filename = export_service.get_export_filename(plan, "pdf")
        assert pdf_filename.endswith(".pdf")
        assert len(pdf_filename) > 4

    def test_export_invalid_plan_raises_error(self, export_service):
        """Test that exporting invalid plans raises appropriate errors
        
        **Validates: Requirements 10.4**
        
        Invalid plans should raise ValueError.
        """
        # Test with non-dict plan
        with pytest.raises(ValueError):
            export_service.export_to_json("not a dict")
        
        with pytest.raises(ValueError):
            export_service.export_to_csv("not a dict")
        
        with pytest.raises(ValueError):
            export_service.export_to_pdf("not a dict")
        
        # Test with plan missing id
        invalid_plan = {"title": "No ID"}
        
        with pytest.raises(ValueError):
            export_service.export_to_json(invalid_plan)
        
        with pytest.raises(ValueError):
            export_service.export_to_csv(invalid_plan)
        
        with pytest.raises(ValueError):
            export_service.export_to_pdf(invalid_plan)

    def test_export_unsupported_format_raises_error(self, export_service):
        """Test that unsupported export formats raise appropriate errors
        
        **Validates: Requirements 10.1, 10.2, 10.3**
        
        Unsupported formats should raise ValueError.
        """
        plan = {
            "id": str(uuid4()),
            "title": "Test Plan",
            "description": "",
            "status": "draft",
            "difficulty_level": "easy",
            "estimated_duration_days": 30,
            "version": 1,
            "tasks": [],
            "milestones": [],
        }
        
        with pytest.raises(ValueError):
            export_service.export_plan(plan, "xml")
        
        with pytest.raises(ValueError):
            export_service.export_plan(plan, "yaml")
        
        with pytest.raises(ValueError):
            export_service.export_plan(plan, "invalid")
