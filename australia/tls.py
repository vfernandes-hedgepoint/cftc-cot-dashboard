"""Optional native Windows trust-store integration for corporate TLS inspection."""

from __future__ import annotations

import importlib.util
import logging
import sys

LOGGER = logging.getLogger(__name__)


def inject_windows_truststore() -> bool:
    """Inject truststore only on Windows when the optional package is available."""
    if sys.platform != "win32":
        return False
    if importlib.util.find_spec("truststore") is None:
        LOGGER.debug("Optional truststore package is not installed; using the Python trust store.")
        return False
    try:
        import truststore

        truststore.inject_into_ssl()
        LOGGER.info("Windows native trust store injected through truststore.")
        return True
    except Exception as exc:
        LOGGER.warning("Windows truststore injection failed (%s); keeping TLS verification enabled.", type(exc).__name__)
        return False
