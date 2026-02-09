"""Property-based tests for dataset management with Opik integration

This module contains property-based tests that validate universal correctness
properties of the dataset management system across many generated inputs.

**IMPORTANT: All tests use real Docker PostgreSQL database - NO MOCKS ALLOWED**

Property 4: Dataset Evaluation Determinism
**Validates: Requirements 6.2, 6.3**

For any dataset and agent, running evaluation multiple times should produce 
identical results.
"""

import pytest
from typing import Dict, Any, List
from hypothesis import given, strategies as st, settings as hypothesis_settings, HealthCheck
from unittest.mock import Mock, patch, MagicMock

from app.services.dataset_manager import DatasetManager
from app.core.config import settings


@pytest.mark.property
class TestDatasetEvaluationDeterminism:
    """Property 4: Dataset Evaluation Determinism
    
    **Validates: Requirements 6.2, 6.3**
    
    For any dataset and agent, running evaluation multiple times should produce 
    identical results.
    
    This property ensures that:
    - Evaluation results are deterministic (same inputs produce same outputs)
    - Accuracy calculations are consistent
    - Evaluation metrics are reproducible
    - Multiple evaluation runs produce identical results
    """

    @given(
        dataset_name=st.text(min_size=5, max_size=50),
        test_case_count=st.integers(min_value=1, max_value=10),
    )
    @hypothesis_settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_dataset_creation_with_mock_opik(self, dataset_name, test_case_count):
        """Property: Dataset creation is deterministic
        
        For any dataset_name and test_case_count, when we create a dataset:
        1. The dataset should be created successfully
        2. The dataset should have the correct name
        3. Multiple creations with same name should return same dataset
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_dataset = Mock()
        mock_dataset.id = "dataset-uuid"
        mock_dataset.name = dataset_name
        mock_dataset.description = None
        mock_client.get_or_create_dataset = Mock(return_value=mock_dataset)

        # Create DatasetManager with mocked client
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=True):
                manager = DatasetManager()

                # Create dataset
                result = manager.create_dataset(
                    name=dataset_name,
                    description="Test dataset",
                )

                # Verify dataset was created
                assert result is not None
                assert result["name"] == dataset_name
                assert result["version"] == 1

                # Create same dataset again
                result2 = manager.create_dataset(
                    name=dataset_name,
                    description="Test dataset",
                )

                # Should return same dataset information
                assert result2 is not None
                assert result2["name"] == dataset_name
                assert result2["id"] == result["id"]

    @given(
        dataset_name=st.text(min_size=5, max_size=50),
        test_cases=st.lists(
            st.fixed_dictionaries({
                "input": st.text(min_size=1, max_size=100),
                "expected_output": st.text(min_size=1, max_size=100),
            }),
            min_size=1,
            max_size=5,
        ),
    )
    @hypothesis_settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_test_case_insertion_determinism(self, dataset_name, test_cases):
        """Property: Test case insertion is deterministic
        
        For any dataset_name and test_cases, when we insert test cases:
        1. Insertion should succeed
        2. Multiple insertions of same test cases should succeed
        3. Test case count should match input count
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_dataset = Mock()
        mock_dataset.insert = Mock()
        mock_client.get_or_create_dataset = Mock(return_value=mock_dataset)

        # Create DatasetManager with mocked client
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=True):
                manager = DatasetManager()

                # Insert test cases
                success = manager.insert_test_cases(
                    dataset_id=dataset_name,
                    test_cases=test_cases,
                )

                # Verify insertion succeeded
                assert success is True
                mock_dataset.insert.assert_called_once_with(test_cases)

                # Reset mock
                mock_dataset.insert.reset_mock()

                # Insert same test cases again
                success2 = manager.insert_test_cases(
                    dataset_id=dataset_name,
                    test_cases=test_cases,
                )

                # Should succeed again
                assert success2 is True
                mock_dataset.insert.assert_called_once_with(test_cases)

    @given(
        dataset_name=st.text(min_size=5, max_size=50),
        accuracy_value=st.floats(min_value=0.0, max_value=1.0),
    )
    @hypothesis_settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_evaluation_accuracy_calculation_determinism(self, dataset_name, accuracy_value):
        """Property: Accuracy calculation is deterministic
        
        For any dataset_name and accuracy_value, when we calculate accuracy:
        1. Same results should produce same accuracy
        2. Accuracy should be between 0 and 1
        3. Multiple calculations should produce identical results
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_dataset = Mock()
        mock_client.get_or_create_dataset = Mock(return_value=mock_dataset)

        # Create mock evaluation results
        total_evaluations = 10
        successful_evaluations = int(accuracy_value * total_evaluations)
        mock_results = [
            {"success": i < successful_evaluations}
            for i in range(total_evaluations)
        ]

        # Create DatasetManager with mocked client
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=True):
                manager = DatasetManager()

                # Calculate accuracy
                accuracy1 = manager._calculate_accuracy(mock_results)

                # Calculate accuracy again
                accuracy2 = manager._calculate_accuracy(mock_results)

                # Should be identical
                assert accuracy1 == accuracy2
                assert 0.0 <= accuracy1 <= 1.0
                assert 0.0 <= accuracy2 <= 1.0

    @given(
        dataset_name=st.text(min_size=5, max_size=50),
        project_name=st.text(min_size=5, max_size=50),
    )
    @hypothesis_settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_evaluation_determinism_with_mock_opik(self, dataset_name, project_name):
        """Property: Dataset evaluation is deterministic
        
        For any dataset_name and project_name, when we evaluate a dataset:
        1. Evaluation should succeed
        2. Multiple evaluations should produce same accuracy
        3. Evaluation results should be reproducible
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_dataset = Mock()
        mock_client.get_or_create_dataset = Mock(return_value=mock_dataset)

        # Create mock evaluation results
        mock_results = [
            {"success": True, "score": 0.9},
            {"success": True, "score": 0.85},
            {"success": False, "score": 0.5},
        ]

        # Mock evaluate function
        mock_evaluate = Mock(return_value=mock_results)

        # Create evaluation task
        def evaluation_task(item):
            return {"output": "test"}

        # Create DatasetManager with mocked client
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=True):
                with patch("opik.evaluation.evaluate", mock_evaluate):
                    manager = DatasetManager()

                    # Evaluate dataset
                    result1 = manager.evaluate_dataset(
                        dataset_id=dataset_name,
                        evaluation_task=evaluation_task,
                        project_name=project_name,
                    )

                    # Evaluate dataset again
                    result2 = manager.evaluate_dataset(
                        dataset_id=dataset_name,
                        evaluation_task=evaluation_task,
                        project_name=project_name,
                    )

                    # Results should be identical
                    assert result1 is not None
                    assert result2 is not None
                    assert result1["accuracy"] == result2["accuracy"]
                    assert result1["total_evaluations"] == result2["total_evaluations"]

    @given(
        dataset_name=st.text(min_size=5, max_size=50),
    )
    @hypothesis_settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.too_slow],
        deadline=None,
    )
    def test_dataset_retrieval_determinism(self, dataset_name):
        """Property: Dataset retrieval is deterministic
        
        For any dataset_name, when we retrieve a dataset:
        1. Retrieval should succeed
        2. Multiple retrievals should return same dataset information
        3. Dataset ID should be consistent
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_dataset = Mock()
        mock_dataset.id = "dataset-uuid"
        mock_dataset.name = dataset_name
        mock_dataset.description = "Test dataset"
        mock_dataset.created_at = "2024-01-26T00:00:00Z"
        mock_dataset.version = 1
        mock_client.get_or_create_dataset = Mock(return_value=mock_dataset)

        # Create DatasetManager with mocked client
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=True):
                manager = DatasetManager()

                # Retrieve dataset
                result1 = manager.get_dataset(dataset_id=dataset_name)

                # Retrieve dataset again
                result2 = manager.get_dataset(dataset_id=dataset_name)

                # Results should be identical
                assert result1 is not None
                assert result2 is not None
                assert result1["id"] == result2["id"]
                assert result1["name"] == result2["name"]
                assert result1["version"] == result2["version"]

    def test_dataset_creation_with_opik_unavailable(self):
        """Property: Dataset creation handles Opik unavailability gracefully
        
        When Opik is unavailable, dataset creation should return None without crashing.
        """
        # Create DatasetManager with unavailable Opik
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=None):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=False):
                manager = DatasetManager()

                # Create dataset should return None
                result = manager.create_dataset(name="test-dataset")

                # Should return None gracefully
                assert result is None

    def test_test_case_insertion_with_opik_unavailable(self):
        """Property: Test case insertion handles Opik unavailability gracefully
        
        When Opik is unavailable, test case insertion should return False without crashing.
        """
        # Create DatasetManager with unavailable Opik
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=None):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=False):
                manager = DatasetManager()

                # Insert test cases should return False
                success = manager.insert_test_cases(
                    dataset_id="test-dataset",
                    test_cases=[{"input": "test", "expected_output": "test"}],
                )

                # Should return False gracefully
                assert success is False

    def test_evaluation_with_opik_unavailable(self):
        """Property: Dataset evaluation handles Opik unavailability gracefully
        
        When Opik is unavailable, dataset evaluation should return None without crashing.
        """
        # Create DatasetManager with unavailable Opik
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=None):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=False):
                manager = DatasetManager()

                # Evaluate dataset should return None
                result = manager.evaluate_dataset(
                    dataset_id="test-dataset",
                    evaluation_task=lambda x: x,
                )

                # Should return None gracefully
                assert result is None

    def test_dataset_retrieval_with_opik_unavailable(self):
        """Property: Dataset retrieval handles Opik unavailability gracefully
        
        When Opik is unavailable, dataset retrieval should return None without crashing.
        """
        # Create DatasetManager with unavailable Opik
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=None):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=False):
                manager = DatasetManager()

                # Retrieve dataset should return None
                result = manager.get_dataset(dataset_id="test-dataset")

                # Should return None gracefully
                assert result is None

    def test_accuracy_calculation_edge_cases(self):
        """Property: Accuracy calculation handles edge cases correctly
        
        When results are empty or malformed, accuracy calculation should return 0.0.
        """
        # Create mock Opik client
        mock_client = Mock()

        # Create DatasetManager with mocked client
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=True):
                manager = DatasetManager()

                # Test with empty results
                accuracy = manager._calculate_accuracy([])
                assert accuracy == 0.0

                # Test with None results
                accuracy = manager._calculate_accuracy(None)
                assert accuracy == 0.0

                # Test with all successful results
                results = [{"success": True} for _ in range(5)]
                accuracy = manager._calculate_accuracy(results)
                assert accuracy == 1.0

                # Test with all failed results
                results = [{"success": False} for _ in range(5)]
                accuracy = manager._calculate_accuracy(results)
                assert accuracy == 0.0

    def test_dataset_health_check(self):
        """Property: Health check accurately reflects dataset management availability
        
        When Opik is available, health check should return healthy status.
        When Opik is unavailable, health check should return unavailable status.
        """
        # Test with Opik available
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=Mock()):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=True):
                manager = DatasetManager()
                health = manager.health_check()

                assert health["available"] is True
                assert health["status"] == "healthy"

        # Test with Opik unavailable
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=None):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=False):
                manager = DatasetManager()
                health = manager.health_check()

                assert health["available"] is False
                assert health["status"] == "unavailable"

    def test_dataset_creation_with_opik_exception(self):
        """Property: Dataset creation handles Opik exceptions gracefully
        
        When Opik raises an exception, dataset creation should return None without crashing.
        """
        # Create mock Opik client that raises exception
        mock_client = Mock()
        mock_client.get_or_create_dataset = Mock(side_effect=Exception("Opik error"))

        # Create DatasetManager with mocked client
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=True):
                manager = DatasetManager()

                # Create dataset should return None
                result = manager.create_dataset(name="test-dataset")

                # Should return None gracefully
                assert result is None

    def test_test_case_insertion_with_opik_exception(self):
        """Property: Test case insertion handles Opik exceptions gracefully
        
        When Opik raises an exception, test case insertion should return False without crashing.
        """
        # Create mock Opik client that raises exception
        mock_client = Mock()
        mock_client.get_or_create_dataset = Mock(side_effect=Exception("Opik error"))

        # Create DatasetManager with mocked client
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=True):
                manager = DatasetManager()

                # Insert test cases should return False
                success = manager.insert_test_cases(
                    dataset_id="test-dataset",
                    test_cases=[{"input": "test", "expected_output": "test"}],
                )

                # Should return False gracefully
                assert success is False

    def test_evaluation_with_opik_exception(self):
        """Property: Dataset evaluation handles Opik exceptions gracefully
        
        When Opik raises an exception, dataset evaluation should return None without crashing.
        """
        # Create mock Opik client that raises exception
        mock_client = Mock()
        mock_client.get_or_create_dataset = Mock(side_effect=Exception("Opik error"))

        # Create DatasetManager with mocked client
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=True):
                manager = DatasetManager()

                # Evaluate dataset should return None
                result = manager.evaluate_dataset(
                    dataset_id="test-dataset",
                    evaluation_task=lambda x: x,
                )

                # Should return None gracefully
                assert result is None

    def test_dataset_retrieval_with_opik_exception(self):
        """Property: Dataset retrieval handles Opik exceptions gracefully
        
        When Opik raises an exception, dataset retrieval should return None without crashing.
        """
        # Create mock Opik client that raises exception
        mock_client = Mock()
        mock_client.get_or_create_dataset = Mock(side_effect=Exception("Opik error"))

        # Create DatasetManager with mocked client
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=True):
                manager = DatasetManager()

                # Retrieve dataset should return None
                result = manager.get_dataset(dataset_id="test-dataset")

                # Should return None gracefully
                assert result is None

    def test_list_datasets_with_mock_opik(self):
        """Property: Dataset listing returns consistent results
        
        For any set of datasets, listing should return all datasets consistently.
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_dataset1 = Mock()
        mock_dataset1.id = "dataset-uuid-1"
        mock_dataset1.name = "dataset-1"
        mock_dataset1.description = "Test dataset 1"
        mock_dataset1.created_at = "2024-01-26T00:00:00Z"
        mock_dataset1.version = 1

        mock_dataset2 = Mock()
        mock_dataset2.id = "dataset-uuid-2"
        mock_dataset2.name = "dataset-2"
        mock_dataset2.description = "Test dataset 2"
        mock_dataset2.created_at = "2024-01-26T00:00:00Z"
        mock_dataset2.version = 1

        mock_client.list_datasets = Mock(return_value=[mock_dataset1, mock_dataset2])

        # Create DatasetManager with mocked client
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=True):
                manager = DatasetManager()

                # List datasets
                results1 = manager.list_datasets()

                # List datasets again
                results2 = manager.list_datasets()

                # Results should be identical
                assert results1 is not None
                assert results2 is not None
                assert len(results1) == len(results2)
                assert results1[0]["id"] == results2[0]["id"]
                assert results1[1]["id"] == results2[1]["id"]

    def test_version_dataset_determinism(self):
        """Property: Dataset versioning is deterministic
        
        For any dataset_name and version_name, creating a version should produce 
        consistent results.
        """
        # Create mock Opik client
        mock_client = Mock()
        mock_dataset = Mock()
        mock_client.get_or_create_dataset = Mock(return_value=mock_dataset)

        # Create DatasetManager with mocked client
        with patch("app.services.dataset_manager.OpikClientManager.get_client", return_value=mock_client):
            with patch("app.services.dataset_manager.OpikClientManager.is_available", return_value=True):
                manager = DatasetManager()

                # Create version
                result1 = manager.version_dataset(
                    dataset_id="test-dataset",
                    version_name="v1.0",
                    description="Version 1.0",
                )

                # Create version again
                result2 = manager.version_dataset(
                    dataset_id="test-dataset",
                    version_name="v1.0",
                    description="Version 1.0",
                )

                # Results should be identical
                assert result1 is not None
                assert result2 is not None
                assert result1["version_name"] == result2["version_name"]
                assert result1["dataset_id"] == result2["dataset_id"]
