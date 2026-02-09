"""Experiment management service for Opik integration

IMPORTANT: Opik SDK is lazy-loaded to avoid hanging on import.
The SDK tries to connect to cloud service during import, which can timeout.
We only import Opik when actually needed.
"""

import logging
from typing import Optional, List, Dict, Any
from datetime import datetime

from app.services.opik_client import OpikClientManager

logger = logging.getLogger(__name__)


class ExperimentService:
    """Service for managing experiments via Opik"""

    def __init__(self):
        """Initialize experiment service
        
        IMPORTANT: Opik client initialization is deferred to first use
        to avoid hanging on import. The client is only initialized when
        actually needed, not at import time.
        """
        # Defer Opik client initialization to first use
        self._client = None

    @property
    def client(self):
        """Lazily initialize and return Opik client"""
        if self._client is None:
            self._client = OpikClientManager.get_client()
        return self._client

    def list_experiments(
        self,
        page: int = 1,
        page_size: int = 20,
        tags: Optional[List[str]] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        search_query: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        List experiments with optional filtering

        Args:
            page: Page number (1-indexed)
            page_size: Number of experiments per page
            tags: Filter by tags
            date_from: Filter experiments created after this date (ISO format)
            date_to: Filter experiments created before this date (ISO format)
            search_query: Search experiments by name or ID

        Returns:
            Dictionary with experiments list and pagination metadata
        """
        if not self.client:
            logger.warning("Opik client not available - cannot list experiments")
            return {
                "experiments": [],
                "pagination": {
                    "page": page,
                    "page_size": page_size,
                    "total": 0,
                    "total_pages": 0,
                },
                "error": "Opik service unavailable",
            }

        try:
            # Get all experiments from Opik
            # Note: Opik SDK doesn't support direct filtering, so we filter in-memory
            all_experiments = self._fetch_all_experiments()

            # Apply filters
            filtered_experiments = self._apply_filters(
                all_experiments,
                tags=tags,
                date_from=date_from,
                date_to=date_to,
                search_query=search_query,
            )

            # Sort by creation date (newest first)
            filtered_experiments.sort(
                key=lambda x: x.get("created_at", ""), reverse=True
            )

            # Apply pagination
            total = len(filtered_experiments)
            total_pages = (total + page_size - 1) // page_size
            start_idx = (page - 1) * page_size
            end_idx = start_idx + page_size

            paginated_experiments = filtered_experiments[start_idx:end_idx]

            return {
                "experiments": paginated_experiments,
                "pagination": {
                    "page": page,
                    "page_size": page_size,
                    "total": total,
                    "total_pages": total_pages,
                },
            }

        except Exception as e:
            logger.error(f"Failed to list experiments: {e}")
            return {
                "experiments": [],
                "pagination": {
                    "page": page,
                    "page_size": page_size,
                    "total": 0,
                    "total_pages": 0,
                },
                "error": str(e),
            }

    def get_experiment(self, experiment_id: str) -> Dict[str, Any]:
        """
        Get experiment details

        Args:
            experiment_id: ID of the experiment

        Returns:
            Dictionary with experiment details
        """
        if not self.client:
            logger.warning("Opik client not available - cannot get experiment")
            return {"error": "Opik service unavailable"}

        try:
            # Fetch experiment from Opik
            # Note: Opik SDK doesn't have direct experiment retrieval by ID
            # We need to list all and find the one with matching ID
            all_experiments = self._fetch_all_experiments()

            for exp in all_experiments:
                if exp.get("id") == experiment_id or exp.get("name") == experiment_id:
                    # Fetch detailed traces for this experiment
                    traces = self._fetch_experiment_traces(exp.get("id"))
                    exp["traces"] = traces
                    exp["traces_count"] = len(traces)

                    # Calculate summary metrics
                    exp["summary"] = self._calculate_summary_metrics(traces)

                    return exp

            return {"error": f"Experiment {experiment_id} not found"}

        except Exception as e:
            logger.error(f"Failed to get experiment {experiment_id}: {e}")
            return {"error": str(e)}

    def _fetch_all_experiments(self) -> List[Dict[str, Any]]:
        """
        Fetch all experiments from Opik

        Returns:
            List of experiment dictionaries
        """
        try:
            if not self.client:
                return []

            # Get all projects (experiments are organized by project)
            projects = self.client.list_projects()

            experiments = []
            for project in projects:
                # Each project contains traces that form an experiment
                project_data = {
                    "id": project.get("id", ""),
                    "name": project.get("name", ""),
                    "created_at": project.get("created_at", ""),
                    "updated_at": project.get("updated_at", ""),
                    "description": project.get("description", ""),
                    "traces_count": 0,
                }

                # Try to get traces count for this project
                try:
                    traces = self.client.get_traces(project_id=project.get("id"))
                    project_data["traces_count"] = len(traces) if traces else 0
                except Exception as e:
                    logger.debug(f"Failed to get traces for project {project.get('id')}: {e}")

                experiments.append(project_data)

            return experiments

        except Exception as e:
            logger.error(f"Failed to fetch experiments: {e}")
            return []

    def _fetch_experiment_traces(self, experiment_id: str) -> List[Dict[str, Any]]:
        """
        Fetch traces for an experiment

        Args:
            experiment_id: ID of the experiment

        Returns:
            List of trace dictionaries
        """
        try:
            if not self.client:
                return []

            # Fetch traces for the project/experiment
            traces = self.client.get_traces(project_id=experiment_id)
            return traces if traces else []

        except Exception as e:
            logger.debug(f"Failed to fetch traces for experiment {experiment_id}: {e}")
            return []

    def _apply_filters(
        self,
        experiments: List[Dict[str, Any]],
        tags: Optional[List[str]] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        search_query: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Apply filters to experiments list

        Args:
            experiments: List of experiments to filter
            tags: Filter by tags
            date_from: Filter experiments created after this date
            date_to: Filter experiments created before this date
            search_query: Search experiments by name or ID

        Returns:
            Filtered list of experiments
        """
        filtered = experiments

        # Filter by search query
        if search_query:
            search_lower = search_query.lower()
            filtered = [
                exp
                for exp in filtered
                if search_lower in exp.get("name", "").lower()
                or search_lower in exp.get("id", "").lower()
                or search_lower in exp.get("description", "").lower()
            ]

        # Filter by date range
        if date_from:
            try:
                date_from_dt = datetime.fromisoformat(date_from.replace("Z", "+00:00"))
                filtered = [
                    exp
                    for exp in filtered
                    if datetime.fromisoformat(
                        exp.get("created_at", "").replace("Z", "+00:00")
                    )
                    >= date_from_dt
                ]
            except Exception as e:
                logger.debug(f"Failed to parse date_from: {e}")

        if date_to:
            try:
                date_to_dt = datetime.fromisoformat(date_to.replace("Z", "+00:00"))
                filtered = [
                    exp
                    for exp in filtered
                    if datetime.fromisoformat(
                        exp.get("created_at", "").replace("Z", "+00:00")
                    )
                    <= date_to_dt
                ]
            except Exception as e:
                logger.debug(f"Failed to parse date_to: {e}")

        # Filter by tags (if experiments have tags)
        if tags:
            filtered = [
                exp
                for exp in filtered
                if any(tag in exp.get("tags", []) for tag in tags)
            ]

        return filtered

    def _calculate_summary_metrics(self, traces: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calculate summary metrics from traces

        Args:
            traces: List of traces

        Returns:
            Dictionary with summary metrics
        """
        if not traces:
            return {
                "total_traces": 0,
                "successful_traces": 0,
                "failed_traces": 0,
                "success_rate": 0.0,
                "avg_duration_ms": 0.0,
                "total_tokens_used": 0,
                "total_cost_usd": 0.0,
            }

        total = len(traces)
        successful = sum(1 for t in traces if t.get("status") == "success")
        failed = total - successful

        # Calculate average duration
        durations = [
            t.get("duration_ms", 0)
            for t in traces
            if t.get("duration_ms") is not None
        ]
        avg_duration = sum(durations) / len(durations) if durations else 0.0

        # Calculate total tokens and cost
        total_tokens = sum(t.get("tokens_used", 0) for t in traces)
        total_cost = sum(t.get("cost_usd", 0.0) for t in traces)

        return {
            "total_traces": total,
            "successful_traces": successful,
            "failed_traces": failed,
            "success_rate": successful / total if total > 0 else 0.0,
            "avg_duration_ms": avg_duration,
            "total_tokens_used": total_tokens,
            "total_cost_usd": total_cost,
        }
