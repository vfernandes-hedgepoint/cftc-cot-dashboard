"""HTTPS sessions verified with the operating system's certificate store (truststore).

On a network that inspects TLS with a company root certificate, that root is installed in Windows/macOS, not in
certifi's bundle, so plain requests fails with SSLError. The old workaround retried with verify=False, which turns
verification off for everyone. truststore keeps verification on and asks the OS which roots to trust.
"""

from __future__ import annotations

import ssl

import requests
import truststore
from requests.adapters import HTTPAdapter


class SystemTrustAdapter(HTTPAdapter):
    """requests adapter whose TLS context is truststore's (OS certificate store); verification is never disabled."""

    def init_poolmanager(self, *args, **kwargs):
        kwargs["ssl_context"] = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        return super().init_poolmanager(*args, **kwargs)

    def proxy_manager_for(self, *args, **kwargs):
        kwargs["ssl_context"] = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        return super().proxy_manager_for(*args, **kwargs)


def system_trust_session(trust_env: bool = True) -> requests.Session:
    """A requests.Session whose https:// requests are verified against the OS certificate store."""
    session = requests.Session()
    session.trust_env = trust_env
    session.mount("https://", SystemTrustAdapter())
    return session
