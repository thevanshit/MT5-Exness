"""MT5 initialization helpers and terminal discovery.

Provides utilities for locating the MT5 terminal executable on the
current operating system and retrieving terminal information once
connected.
"""

from __future__ import annotations

import platform
from pathlib import Path
from typing import Any

from mt5_exness.logging import get_logger

logger = get_logger(__name__)


def detect_terminal_path() -> str | None:
    """Detect the MT5 terminal executable path for the current OS.

    Searches common installation locations for ``terminal64.exe``:
    - **Windows**: Program Files, AppData/Roaming
    - **macOS**: Applications directory (Wine/Crossover)
    - **Linux**: Wine ``drive_c``, ``/opt/mt5``

    Returns:
        Absolute path to ``terminal64.exe`` if found, ``None`` otherwise.
    """
    system = platform.system()
    candidates: list[Path] = []

    if system == "Windows":
        candidates = [
            Path("C:/Program Files/MetaTrader 5/terminal64.exe"),
            Path("C:/Program Files (x86)/MetaTrader 5/terminal64.exe"),
            Path.home() / "AppData/Roaming/MetaQuotes/Terminal",
        ]

    elif system == "Darwin":  # macOS — Wine / Crossover
        candidates = [
            Path.home() / "Applications/MT5/terminal64.exe",
            Path("/Applications/MT5/terminal64.exe"),
        ]

    elif system == "Linux":  # Linux — Wine
        candidates = [
            Path.home() / ".wine/drive_c/Program Files/MetaTrader 5/terminal64.exe",
            Path("/opt/mt5/terminal64.exe"),
        ]

    for candidate in candidates:
        if candidate.exists():
            logger.info("MT5 terminal detected", path=str(candidate))
            return str(candidate)

    logger.info(
        "MT5 terminal path not detected automatically",
        system=system,
    )
    return None


def get_terminal_info() -> dict[str, Any] | None:
    """Get MT5 terminal information if connected.

    Requires an active connection via ``mt5.initialize()``.

    Returns:
        Dictionary with terminal properties, or ``None`` if not connected:

        - ``name`` — Terminal name
        - ``company`` — Broker company name
        - ``server`` — Connected server
        - ``path`` — Terminal executable path
        - ``data_path`` — Data directory path
        - ``maxbars`` — Maximum bars in history
        - ``language`` — Interface language code
        - ``build`` — Terminal build number
        - ``community_account`` — MQL5 community account
        - ``trade_allowed`` — Whether trading is enabled
        - ``dlls_allowed`` — Whether DLL imports are enabled
        - ``connected`` — Connection state to trade server
    """
    try:
        import MetaTrader5 as mt5  # noqa: PLC0415
    except ImportError:
        logger.error(
            "MetaTrader5 package not installed — cannot get terminal info"
        )
        return None

    try:
        info = mt5.terminal_info()
        if info is None:
            return None

        return {
            "name": info.name,
            "company": info.company,
            "server": info.server,
            "path": info.path,
            "data_path": info.data_path,
            "maxbars": info.maxbars,
            "language": info.language,
            "build": info.build,
            "community_account": info.community_account,
            "trade_allowed": info.trade_allowed,
            "dlls_allowed": info.dlls_allowed,
            "connected": info.connected,
        }
    except Exception as e:
        logger.error("Failed to get terminal info", error=str(e))
        return None
