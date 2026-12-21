import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from australia.tls import inject_windows_truststore


class AustraliaTlsTests(unittest.TestCase):
    def test_truststore_is_optional_and_not_active_on_non_windows(self):
        with patch("australia.tls.sys.platform", "linux"):
            self.assertFalse(inject_windows_truststore())

    def test_truststore_is_optional_when_package_is_missing(self):
        with patch("australia.tls.sys.platform", "win32"), patch(
            "australia.tls.importlib.util.find_spec", return_value=None
        ):
            self.assertFalse(inject_windows_truststore())

    def test_truststore_injection_success_is_reported(self):
        fake_truststore = type("Truststore", (), {"inject_into_ssl": lambda: None})
        with patch("australia.tls.sys.platform", "win32"), patch(
            "australia.tls.importlib.util.find_spec", return_value=object()
        ), patch.dict("sys.modules", {"truststore": fake_truststore}):
            self.assertTrue(inject_windows_truststore())


if __name__ == "__main__":
    unittest.main()
