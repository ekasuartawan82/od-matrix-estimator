"""
test_unit_of_work_edge_cases.py
===============================

Edge case tests for UnitOfWork, focusing on defensive error handling
and ensuring resource cleanup even during catastrophic failures.
"""

import pytest
from unittest.mock import MagicMock, patch
from od_matrix_app.repositories.unit_of_work import UnitOfWork


class TestUnitOfWorkEdgeCases:

    @pytest.fixture
    def mock_uow(self):
        """Creates a UnitOfWork with a mocked session."""
        with patch(
            "od_matrix_app.repositories.unit_of_work.get_session"
        ) as mock_get_session:
            mock_session = MagicMock()
            mock_get_session.return_value = mock_session
            uow = UnitOfWork()
            yield uow, mock_session

    def test_rollback_failure_still_closes_session(self, mock_uow):
        """
        Test: If rollback() raises an exception, close() MUST still be called.
        """
        uow, mock_session = mock_uow

        # Setup: rollback raises exception
        mock_session.rollback.side_effect = RuntimeError("Critical Rollback Failure")

        # Act
        try:
            with uow:
                raise ValueError("Original Error")
        except ValueError:
            pass  # We expect the original error to bubble up

        # Assert
        # 1. Rollback was attempted (due to ValueError)
        mock_session.rollback.assert_called_once()

        # 2. Close was called (despite rollback failure)
        mock_session.close.assert_called_once()

    def test_close_failure_is_logged(self, mock_uow):
        """
        Test: If close() fails, it is logged and does not crash the app.
        """
        uow, mock_session = mock_uow
        mock_session.close.side_effect = RuntimeError("Connection Stuck")

        # We need to capture logs
        with patch("od_matrix_app.repositories.unit_of_work.logger") as mock_logger:
            with uow:
                pass  # Normal execution

            # Assert
            mock_session.close.assert_called_once()
            # Verify error was logged
            mock_logger.error.assert_called_with("Close failed: Connection Stuck")

    def test_successful_commit_no_rollback_attempted(self, mock_uow):
        """
        Test: On success, commit is called and rollback is NOT called.
        """
        uow, mock_session = mock_uow

        with uow:
            uow.commit()

        mock_session.commit.assert_called_once()
        mock_session.rollback.assert_not_called()
        mock_session.close.assert_called_once()
