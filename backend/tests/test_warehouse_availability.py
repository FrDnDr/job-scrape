from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


class WarehouseAvailabilityTests(unittest.TestCase):
    def test_warehouse_failure_keeps_other_routes_available_and_retries(self) -> None:
        with TemporaryDirectory() as directory:
            warehouse_dir = Path(directory) / "warehouse"
            url = f"sqlite:///{warehouse_dir / 'jobs.db'}"
            with (
                patch.object(settings, "database_url", url),
                patch("app.db.session._session_factory", None),
                TestClient(app) as client,
            ):
                self.assertEqual(client.get("/health").status_code, 200)
                self.assertEqual(client.get("/sources").status_code, 200)

                response = client.get("/jobs/db")
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json(), {"detail": "Job warehouse unavailable."})

                warehouse_dir.mkdir()
                response = client.get("/jobs/db")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["jobs"], [])
