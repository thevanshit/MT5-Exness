"""Error code definitions and MT5 return code mappings for MT5-Exness automation."""

from __future__ import annotations

from typing import Final

# Error code prefixes
ERR_CONNECTION: Final[str] = "MT5_CONN"
ERR_AUTH: Final[str] = "MT5_AUTH"
ERR_TRADE: Final[str] = "MT5_TRADE"
ERR_MARKET_DATA: Final[str] = "MT5_MDATA"
ERR_CONFIG: Final[str] = "MT5_CFG"
ERR_VALIDATION: Final[str] = "MT5_VAL"
ERR_SHUTDOWN: Final[str] = "MT5_SHUT"
ERR_UNKNOWN: Final[str] = "MT5_UNKNOWN"

# MT5 Return Codes (from MetaTrader5 module)
# These are the possible return codes from MT5 trade requests
MT5_RETCODE_MAP: Final[dict[int, str]] = {
    10004: "Requote",
    10006: "Request rejected",
    10007: "Request canceled by trader",
    10008: "Order placed successfully",
    10009: "Request completed successfully",
    10010: "Only partial order filled",
    10011: "Order processing error",
    10012: "Order canceled",
    10013: "Invalid request",
    10014: "Invalid volume",
    10015: "Invalid price",
    10016: "Invalid stops (SL/TP)",
    10017: "Trade is disabled",
    10018: "Market is closed",
    10019: "Not enough money",
    10020: "Prices changed",
    10021: "Market order offset",
    10022: "Invalid request parameters",
    10023: "Trade is too frequent",
    10024: "No trades allowed",
    10025: "Too many pending orders",
    10026: "Invalid order type",
    10027: "Position already closed",
}


def get_retcode_description(code: int) -> str:
    """Get human-readable description for an MT5 return code.

    Args:
        code: MT5 trade return code.

    Returns:
        Human-readable description, or 'Unknown return code {code}' if not found.
    """
    return MT5_RETCODE_MAP.get(code, f"Unknown return code ({code})")


# MT5 Last Error Codes
MT5_LAST_ERROR_DESCRIPTIONS: Final[dict[int, str]] = {
    0: "No error",
    1: "Unexpected error",
    2: "Wrong password",
    3: "Wrong account",
    4: "Account disabled",
    5: "Account blocked",
    6: "No connection to trade server",
    7: "Connection too old / invalid version",
    8: "Wrong server name",
    9: "Not initialized",
    10: "No time",
    11: "No results",
    12: "Automatic connections disabled (terminal)",
    13: "Login time exceeded",
    14: "Wrong IP address",
    15: "Wrong agent",
    16: "No web access (IP blocked)",
    17: "Automatic connections disabled (account)",
    18: "License is not active",
    19: "Trade server busy",
    20: "No ping answer",
    21: "Other error",
    22: "Wrong trading group",
    23: "Trade server not found",
    24: "Trade server is still logging in",
    25: "Account is for another server",
    26: "Market is closed for trading",
}
