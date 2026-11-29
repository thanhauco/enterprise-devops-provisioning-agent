"""Optional Azure Monitor OpenTelemetry bootstrap."""
from __future__ import annotations

import logging
import os


def configure_telemetry() -> bool:
    connection_string = os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING")
    if not connection_string:
        return False
    try:
        from azure.monitor.opentelemetry import configure_azure_monitor
    except ImportError:
        logging.getLogger(__name__).warning("azure-monitor-opentelemetry is not installed")
        return False
    configure_azure_monitor(connection_string=connection_string)
    return True
