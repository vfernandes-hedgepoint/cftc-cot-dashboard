"""TLS fix: _request_text must never retry with verify=False, and HTTPS uses the OS certificate store (truststore).

Reproduces the old bug: on SSLError, both _request_text functions (ComexStat updater and GLAM NDVI) sent a second
request with verify=False.
"""

import unittest
from unittest.mock import patch

import requests
import truststore

import comexstat_cotton_exports_updater as comexstat
from cotton_weather import glam_ndvi
from tls_system_certificates import system_trust_session


class SystemTrustSessionTest(unittest.TestCase):
    def test_https_adapter_uses_truststore_context(self):
        with system_trust_session() as session:
            adapter = session.get_adapter("https://example.org/")
            context = adapter.poolmanager.connection_pool_kw["ssl_context"]
        self.assertIsInstance(context, truststore.SSLContext)

    def test_trust_env_is_passed_through(self):
        with system_trust_session(trust_env=False) as session:
            self.assertFalse(session.trust_env)


class NoInsecureRetryTest(unittest.TestCase):
    # Patch Session.request, not Session.get: requests.get(...) (the old ComexStat code) and session.get(...) both
    # end there, so the old code is caught by the verify=False retry and not by a real network call.
    def test_comexstat_request_text_raises_ssl_error_without_verify_false(self):
        with patch.object(requests.Session, "request", side_effect=requests.exceptions.SSLError("bad cert")) as request:
            with self.assertRaises(requests.exceptions.SSLError):
                comexstat._request_text("https://example.org/")
        self.assertEqual(request.call_count, 1)
        for call in request.call_args_list:
            self.assertNotEqual(call.kwargs.get("verify"), False)

    def test_glam_request_text_never_sends_verify_false(self):
        with patch.object(requests.Session, "request", side_effect=requests.exceptions.SSLError("bad cert")) as request, \
                patch.object(glam_ndvi.time, "sleep"):
            with self.assertRaises(glam_ndvi.GlamNdviError):
                glam_ndvi._request_text("https://example.org/")
        # 3 attempts x (trust_env True/False); before the fix it was 3 x 2 x (verify True/False) = 12 requests.
        self.assertEqual(request.call_count, 6)
        for call in request.call_args_list:
            self.assertNotEqual(call.kwargs.get("verify"), False)


if __name__ == "__main__":
    unittest.main()
