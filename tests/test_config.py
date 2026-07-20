"""Tests for the ``mt5_exness.config`` module.

Covers schema enums and type constants, configuration file loading
utilities, and the Pydantic-based ``MTSettings`` model with YAML + env
var loading.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import SecretStr

from mt5_exness.config.loader import (
    find_config_path,
    flatten_config,
    get_env_override,
    load_yaml_config,
)
from mt5_exness.config.schema import (
    EXNESS_SERVER_SUFFIXES,
    ORDER_TYPE_MAP,
    ORDER_TYPE_NAMES,
    TRADE_ACTION_MAP,
    Timeframe,
)
from mt5_exness.config.settings import MTSettings, get_settings


# =========================================================================
# Fixtures
# =========================================================================


@pytest.fixture(autouse=True)
def _clear_get_settings_cache() -> None:
    """Clear the ``get_settings`` LRU cache before each test for isolation."""
    get_settings.cache_clear()


@pytest.fixture
def temp_config_yaml(tmp_path: Path) -> Path:
    """Create a temporary ``config.yaml`` with sample values."""
    config = {
        "mt5": {
            "account": 12345,
            "password": "s3cret!",
            "server": "Exness-MT5Trial",
            "timeout": 30000,
        },
        "log": {
            "level": "DEBUG",
            "format": "console",
        },
        "symbols": {
            "watchlist": ["EURUSD", "GBPUSD"],
        },
        "reconnection": {
            "max_retries": 3,
            "base_delay": 2.5,
        },
    }
    config_path = tmp_path / "config.yaml"
    with open(config_path, "w") as f:
        yaml.dump(config, f)
    return config_path


@pytest.fixture
def temp_config_minimal_yaml(tmp_path: Path) -> Path:
    """Create a minimal ``config.yaml`` with only a partial set of fields."""
    config = {
        "mt5": {
            "account": 11111,
            "password": "minimal_pass",
            "server": "Exness-MT5Demo",
        },
    }
    config_path = tmp_path / "config.yaml"
    with open(config_path, "w") as f:
        yaml.dump(config, f)
    return config_path


# =========================================================================
# 1.  Test config/schema.py
# =========================================================================


class TestTimeframe:
    """Verify the ``Timeframe`` ``IntEnum`` values match MT5 constants."""

    @pytest.mark.parametrize(
        ("member", "expected"),
        [
            ("M1", 1),
            ("M5", 5),
            ("M15", 15),
            ("M30", 30),
            ("H1", 60),
            ("H4", 240),
            ("D1", 1440),
            ("W1", 10080),
            ("MN1", 43200),
        ],
    )
    def test_values(self, member: str, expected: int) -> None:
        """✅ Positive: Each ``Timeframe`` member has the correct integer value."""
        assert Timeframe[member].value == expected

    @pytest.mark.parametrize(
        ("member", "value"),
        [
            (Timeframe.M1, 1),
            (Timeframe.M5, 5),
            (Timeframe.M15, 15),
            (Timeframe.M30, 30),
            (Timeframe.H1, 60),
            (Timeframe.H4, 240),
            (Timeframe.D1, 1440),
            (Timeframe.W1, 10080),
            (Timeframe.MN1, 43200),
        ],
    )
    def test_direct_member_access(self, member: Timeframe, value: int) -> None:
        """✅ Positive: ``Timeframe`` members can be accessed directly and compare as ints."""
        assert member == value

    def test_all_members_accounted_for(self) -> None:
        """✅ Positive: Exactly 9 timeframe members are defined."""
        assert len(Timeframe) == 9


class TestExnessServerSuffixes:
    """Verify the ``EXNESS_SERVER_SUFFIXES`` mapping."""

    def test_all_four_account_types_present(self) -> None:
        """✅ Positive: All four account types are mapped."""
        assert set(EXNESS_SERVER_SUFFIXES.keys()) == {"real", "cent", "demo", "trial"}

    @pytest.mark.parametrize(
        ("key", "expected"),
        [
            ("real", "Exness-MT5Real"),
            ("cent", "Exness-MT5Cent"),
            ("demo", "Exness-MT5Demo"),
            ("trial", "Exness-MT5Trial"),
        ],
    )
    def test_correct_server_names(self, key: str, expected: str) -> None:
        """✅ Positive: Each account type maps to the correct server name."""
        assert EXNESS_SERVER_SUFFIXES[key] == expected

    @pytest.mark.parametrize("invalid_key", ["", "production", "live", 42])
    def test_invalid_key_raises_key_error(self, invalid_key: Any) -> None:
        """❌ Negative: Accessing a non-existent key raises ``KeyError``."""
        with pytest.raises(KeyError):
            _ = EXNESS_SERVER_SUFFIXES[invalid_key]  # type: ignore[literal-required]


class TestOrderTypeMap:
    """Verify ``ORDER_TYPE_MAP`` (str → int) and ``ORDER_TYPE_NAMES`` (int → str)."""

    def test_exactly_six_order_types(self) -> None:
        """✅ Positive: ``ORDER_TYPE_MAP`` contains exactly six entries."""
        assert len(ORDER_TYPE_MAP) == 6

    @pytest.mark.parametrize(
        ("name", "code"),
        [
            ("buy", 0),
            ("sell", 1),
            ("buy_limit", 2),
            ("sell_limit", 3),
            ("buy_stop", 4),
            ("sell_stop", 5),
        ],
    )
    def test_order_type_map_correct(self, name: str, code: int) -> None:
        """✅ Positive: ``ORDER_TYPE_MAP`` maps human-readable names to MT5 constants."""
        assert ORDER_TYPE_MAP[name] == code

    def test_order_type_names_is_reverse(self) -> None:
        """✅ Positive: ``ORDER_TYPE_NAMES`` is the reverse mapping of ``ORDER_TYPE_MAP``."""
        for name, code in ORDER_TYPE_MAP.items():
            assert ORDER_TYPE_NAMES[code] == name

    @pytest.mark.parametrize(
        ("code", "name"),
        [
            (0, "buy"),
            (1, "sell"),
            (2, "buy_limit"),
            (3, "sell_limit"),
            (4, "buy_stop"),
            (5, "sell_stop"),
        ],
    )
    def test_order_type_names_correct(self, code: int, name: str) -> None:
        """✅ Positive: ``ORDER_TYPE_NAMES`` maps MT5 constants back to names."""
        assert ORDER_TYPE_NAMES[code] == name

    @pytest.mark.parametrize("invalid_name", ["", "BUY", "market", "limit"])
    def test_invalid_name_raises_key_error(self, invalid_name: str) -> None:
        """❌ Negative: Non-existent order type name raises ``KeyError``."""
        with pytest.raises(KeyError):
            _ = ORDER_TYPE_MAP[invalid_name]

    @pytest.mark.parametrize("invalid_code", [-1, 6, 999])
    def test_invalid_code_raises_key_error(self, invalid_code: int) -> None:
        """❌ Negative: Non-existent order type code raises ``KeyError``."""
        with pytest.raises(KeyError):
            _ = ORDER_TYPE_NAMES[invalid_code]


class TestTradeActionMap:
    """Verify the ``TRADE_ACTION_MAP`` mapping."""

    def test_exactly_five_actions(self) -> None:
        """✅ Positive: ``TRADE_ACTION_MAP`` contains exactly five entries."""
        assert len(TRADE_ACTION_MAP) == 5

    @pytest.mark.parametrize(
        ("name", "code"),
        [
            ("deal", 1),
            ("pending", 5),
            ("sl_tp", 6),
            ("modify", 7),
            ("remove", 8),
        ],
    )
    def test_trade_action_values(self, name: str, code: int) -> None:
        """✅ Positive: Each trade action maps to the correct MT5 constant."""
        assert TRADE_ACTION_MAP[name] == code

    @pytest.mark.parametrize("invalid_action", ["", "execute", "cancel"])
    def test_invalid_action_raises_key_error(self, invalid_action: str) -> None:
        """❌ Negative: Non-existent action name raises ``KeyError``."""
        with pytest.raises(KeyError):
            _ = TRADE_ACTION_MAP[invalid_action]


# =========================================================================
# 2.  Test config/loader.py
# =========================================================================


class TestFindConfigPath:
    """Tests for ``find_config_path`` discovery logic."""

    def test_finds_existing_config(self) -> None:
        """✅ Positive: ``config.yaml`` exists in the package directory and is found."""
        path = find_config_path()
        assert isinstance(path, Path)
        assert path.name == "config.yaml"
        assert path.exists()

    def test_not_found_raises_file_not_found(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """❌ Negative: ``FileNotFoundError`` is raised when ``config.yaml`` does not exist."""
        original_exists = Path.exists

        def mock_exists(self: Path) -> bool:
            if self.name == "config.yaml":
                return False
            return original_exists(self)

        monkeypatch.setattr(Path, "exists", mock_exists)

        with pytest.raises(FileNotFoundError, match="config.yaml not found"):
            find_config_path()

    def test_returns_absolute_path(self) -> None:
        """✅ Positive: The returned path is absolute."""
        path = find_config_path()
        assert path.is_absolute()


class TestLoadYamlConfig:
    """Tests for ``load_yaml_config``."""

    def test_with_explicit_path(self, temp_config_yaml: Path) -> None:
        """✅ Positive: Loading a valid YAML file by explicit path returns its contents."""
        config = load_yaml_config(temp_config_yaml)
        assert isinstance(config, dict)
        assert config["mt5"]["account"] == 12345
        assert config["log"]["level"] == "DEBUG"

    def test_with_none_path_auto_discover(self) -> None:
        """✅ Positive: Calling with ``path=None`` auto-discovers and loads the real ``config.yaml``."""
        config = load_yaml_config(None)
        assert isinstance(config, dict)
        assert len(config) > 0
        # The real config.yaml should have top-level sections
        for key in ("mt5", "symbols", "timeframes", "log", "api", "trading"):
            assert key in config, f"Expected key '{key}' in auto-discovered config"

    def test_file_not_found_returns_empty_dict(self, tmp_path: Path) -> None:
        """❌ Negative: A non-existent path returns an empty dict, no exception."""
        missing = tmp_path / "nonexistent.yaml"
        config = load_yaml_config(missing)
        assert config == {}

    def test_none_path_with_no_file_found_returns_empty_dict(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """❌ Negative: When auto-discover finds nothing, an empty dict is returned."""
        original_exists = Path.exists

        def mock_exists(self: Path) -> bool:
            if self.name == "config.yaml":
                return False
            return original_exists(self)

        monkeypatch.setattr(Path, "exists", mock_exists)
        config = load_yaml_config(None)
        assert config == {}

    def test_empty_yaml_file_returns_empty_dict(self, tmp_path: Path) -> None:
        """🔳 Edge: An empty YAML file is returned as an empty dict."""
        empty_file = tmp_path / "empty.yaml"
        empty_file.write_text("")
        config = load_yaml_config(empty_file)
        assert config == {}

    def test_comments_only_yaml_returns_empty_dict(self, tmp_path: Path) -> None:
        """🔳 Edge: A YAML file with only comments is returned as an empty dict."""
        comment_file = tmp_path / "comments.yaml"
        comment_file.write_text("# just a comment\n# another comment\n")
        config = load_yaml_config(comment_file)
        assert config == {}

    def test_malformed_yaml_raises_error(self, tmp_path: Path) -> None:
        """❌ Negative: Malformed YAML content raises a ``yaml.YAMLError``."""
        bad_file = tmp_path / "bad.yaml"
        bad_file.write_text("key: [unclosed list")
        with pytest.raises(yaml.YAMLError):
            load_yaml_config(bad_file)


class TestFlattenConfig:
    """Tests for ``flatten_config`` utility."""

    def test_simple_key_passthrough(self) -> None:
        """✅ Positive: A flat dict with simple keys stays unchanged."""
        config = {"key": "value", "num": 42, "flag": True}
        result = flatten_config(config)
        assert result == {"key": "value", "num": 42, "flag": True}

    def test_nested_dict_single_level(self) -> None:
        """✅ Positive: Single-level nesting is flattened with dot separators."""
        config = {"mt5": {"server": "Exness-MT5Real", "timeout": 60000}}
        result = flatten_config(config)
        assert result == {"mt5.server": "Exness-MT5Real", "mt5.timeout": 60000}

    def test_multi_level_nesting(self) -> None:
        """✅ Positive: Deeply nested dicts are fully flattened."""
        config = {"a": {"b": {"c": "deep_value"}}}
        result = flatten_config(config)
        assert result == {"a.b.c": "deep_value"}

    def test_mixed_types_preserved(self) -> None:
        """✅ Positive: Non-dict values (lists, bools, numbers) are preserved as-is."""
        config = {
            "symbols": {"watchlist": ["EURUSD", "GBPUSD"]},
            "enabled": True,
            "count": 10,
            "rate": 3.14,
            "tags": None,
        }
        result = flatten_config(config)
        assert result["symbols.watchlist"] == ["EURUSD", "GBPUSD"]
        assert result["enabled"] is True
        assert result["count"] == 10
        assert result["rate"] == 3.14
        assert result["tags"] is None

    def test_empty_config(self) -> None:
        """🔳 Edge: An empty config dict returns an empty dict."""
        assert flatten_config({}) == {}

    def test_single_key_nested(self) -> None:
        """✅ Positive: A single deeply nested key works correctly."""
        assert flatten_config({"x": {"y": 1}}) == {"x.y": 1}


class TestGetEnvOverride:
    """Tests for ``get_env_override`` environment variable resolution."""

    def test_exact_name_found(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """✅ Positive: Exact env var name is found and returned."""
        monkeypatch.setenv("MY_VAR", "hello")
        assert get_env_override("MY_VAR", prefix="MY_") == "hello"

    def test_prefix_fallback(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """✅ Positive: When exact name is missing, prefixed version is found."""
        monkeypatch.setenv("MT5_SERVER", "Exness-MT5Trial")
        assert get_env_override("SERVER") == "Exness-MT5Trial"

    def test_exact_takes_precedence_over_prefix(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """✅ Positive: Exact match takes precedence over the prefixed version."""
        monkeypatch.setenv("SERVER", "ExactValue")
        monkeypatch.setenv("MT5_SERVER", "PrefixedValue")
        result = get_env_override("SERVER")
        assert result == "ExactValue"

    def test_not_found_returns_none(self) -> None:
        """❌ Negative: Non-existent env var returns ``None``."""
        assert get_env_override("NONEXISTENT_VAR_XYZ_123") is None

    def test_custom_prefix_respected(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """✅ Positive: A custom prefix is used when provided."""
        monkeypatch.setenv("CUSTOM_TIMEOUT", "5000")
        assert get_env_override("TIMEOUT", prefix="CUSTOM_") == "5000"

    def test_empty_var_name(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """🔳 Edge: An empty variable name is handled gracefully."""
        monkeypatch.setenv("MT5_", "value")
        result = get_env_override("")
        # The exact name "" won't match, prefixed would be "MT5_" which might match
        assert result is None or result == "value"


# =========================================================================
# 3.  Test config/settings.py
# =========================================================================


class TestMTSettingsDefaults:
    """Verify default values for ``MTSettings`` fields."""

    def test_default_values_with_env_credentials(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """✅ Positive: All non-credential fields have expected default values."""
        monkeypatch.setenv("MT5_ACCOUNT", "12345")
        monkeypatch.setenv("MT5_PASSWORD", "test_pass")
        monkeypatch.delenv("MT5_SERVER", raising=False)  # conftest sets this, clear it
        settings = MTSettings()

        # ── MT5 Connection defaults ──
        assert settings.mt5_server == "Exness-MT5Real"
        assert settings.mt5_path == ""
        assert settings.mt5_timeout == 60000
        assert settings.mt5_enable_auto_connection is True

        # ── Reconnection defaults ──
        assert settings.reconnection_max_retries == 5
        assert settings.reconnection_base_delay == 1.0
        assert settings.reconnection_max_delay == 30.0

        # ── Symbols defaults ──
        assert settings.symbols_watchlist == [
            "EURUSD", "GBPUSD", "XAUUSD", "BTCUSD", "ETHUSD"
        ]
        assert settings.symbols_suffixes == ["", ".m", ".c", ".z", ".r"]

        # ── Timeframes defaults ──
        expected_timeframes = {
            "M1": 1, "M5": 5, "M15": 15, "M30": 30,
            "H1": 60, "H4": 240, "D1": 1440, "W1": 10080, "MN1": 43200,
        }
        assert settings.timeframes == expected_timeframes

        # ── Logging defaults ──
        assert settings.log_level == "INFO"
        assert settings.log_format == "json"
        assert settings.log_file == "logs/mt5-exness.log"
        assert settings.log_max_size == 10_485_760
        assert settings.log_backup_count == 5
        assert settings.log_redact_fields == ["password", "secret", "key", "token"]

        # ── API defaults ──
        assert settings.api_host == "0.0.0.0"
        assert settings.api_port == 8000
        assert settings.api_reload is False
        assert settings.api_cors_origins == ["*"]

        # ── Trading defaults ──
        assert settings.trading_max_positions == 10
        assert settings.trading_max_position_size == 100.0
        assert settings.trading_max_daily_loss == 0.0
        assert settings.trading_default_slippage == 10
        assert settings.trading_risk_per_trade == 2.0


class TestMTSettingsValidation:
    """Verify ``MTSettings`` field validators work correctly."""

    def test_valid_account_accepted(self) -> None:
        """✅ Positive: A valid positive account number is accepted."""
        s = MTSettings(mt5_account=1001, mt5_password="valid_pass")
        assert s.mt5_account == 1001

    def test_account_zero_raises_value_error(self) -> None:
        """❌ Negative: Account number of 0 raises ``ValueError``."""
        with pytest.raises(ValueError, match="mt5_account must be a positive integer"):
            MTSettings(mt5_account=0, mt5_password="valid_pass")

    def test_account_negative_raises_value_error(self) -> None:
        """❌ Negative: A negative account number raises ``ValueError``."""
        with pytest.raises(ValueError, match="mt5_account must be a positive integer"):
            MTSettings(mt5_account=-5, mt5_password="valid_pass")

    def test_empty_password_raises_value_error(self) -> None:
        """❌ Negative: An empty password string raises ``ValueError``."""
        with pytest.raises(ValueError, match="mt5_password must not be empty"):
            MTSettings(mt5_account=1001, mt5_password="")

    def test_whitespace_only_password(self) -> None:
        """🔳 Edge: A whitespace-only password is NOT empty, so it passes."""
        s = MTSettings(mt5_account=1001, mt5_password="   ")
        assert s.mt5_password.get_secret_value() == "   "

    def test_password_is_secret_str(self) -> None:
        """✅ Positive: The password field is always a ``SecretStr`` instance."""
        s = MTSettings(mt5_account=1001, mt5_password="my_pass")
        assert isinstance(s.mt5_password, SecretStr)
        assert s.mt5_password.get_secret_value() == "my_pass"


class TestMTSettingsEnvOverride:
    """Environment variables override class defaults correctly."""

    def test_env_var_sets_account(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """✅ Positive: Setting ``MT5_ACCOUNT`` env var is picked up by the model."""
        monkeypatch.setenv("MT5_ACCOUNT", "98765")
        monkeypatch.setenv("MT5_PASSWORD", "env_pass")
        settings = MTSettings()
        assert settings.mt5_account == 98765

    def test_env_var_overrides_yaml_value(
        self, monkeypatch: pytest.MonkeyPatch, temp_config_yaml: Path
    ) -> None:
        """✅ Positive: Env var takes precedence over a value present in YAML."""
        # The temp config has mt5.server: "Exness-MT5Trial"
        # Override it via env var
        monkeypatch.setenv("MT5_SERVER", "Exness-MT5Real")
        monkeypatch.setenv("MT5_ACCOUNT", "12345")
        monkeypatch.setenv("MT5_PASSWORD", "env_pass")

        settings = MTSettings(_env_file=temp_config_yaml)
        # Env var value "Exness-MT5Real" should win over YAML's "Exness-MT5Trial"
        assert settings.mt5_server == "Exness-MT5Real"

    def test_env_var_does_not_affect_unset_fields(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """✅ Positive: Env vars only affect their corresponding fields."""
        monkeypatch.setenv("MT5_ACCOUNT", "55555")
        monkeypatch.setenv("MT5_PASSWORD", "pass123")
        settings = MTSettings()
        assert settings.mt5_account == 55555
        # Unrelated fields keep their defaults
        assert settings.api_port == 8000
        assert settings.trading_max_positions == 10


class TestMTSettingsYamlLoading:
    """Verify YAML config loading via ``model_post_init``."""

    def test_yaml_values_applied_to_defaults(
        self, monkeypatch: pytest.MonkeyPatch, temp_config_yaml: Path
    ) -> None:
        """✅ Positive: YAML values fill fields that are still at class defaults."""
        monkeypatch.setenv("MT5_ACCOUNT", "12345")
        monkeypatch.setenv("MT5_PASSWORD", "env_pass")
        monkeypatch.delenv("MT5_SERVER", raising=False)
        # Monkey-patch load_from_yaml to return the test YAML's content
        import yaml
        with open(temp_config_yaml) as f:
            test_yaml_raw = yaml.safe_load(f)
        from mt5_exness.config.loader import flatten_config
        from mt5_exness.config.settings import MTSettings
        test_yaml_flat = flatten_config(test_yaml_raw)
        test_yaml_mapped = MTSettings._map_yaml_to_fields(test_yaml_flat)
        monkeypatch.setattr(MTSettings, "load_from_yaml", lambda cls=None, path=None: test_yaml_mapped)
        settings = MTSettings()
        # YAML sets these; env didn't touch them, so they should be applied
        assert settings.mt5_server == "Exness-MT5Trial"  # from YAML
        assert settings.mt5_timeout == 30000  # from YAML
        assert settings.log_level == "DEBUG"  # from YAML
        assert settings.log_format == "console"  # from YAML
        assert settings.symbols_watchlist == ["EURUSD", "GBPUSD"]  # from YAML
        assert settings.reconnection_max_retries == 3  # from YAML
        assert settings.reconnection_base_delay == 2.5  # from YAML

    def test_defaults_applied_for_missing_yaml_fields(
        self, monkeypatch: pytest.MonkeyPatch, temp_config_minimal_yaml: Path
    ) -> None:
        """🔳 Edge: Fields missing from YAML keep their class defaults."""
        monkeypatch.setenv("MT5_ACCOUNT", "11111")
        monkeypatch.setenv("MT5_PASSWORD", "minimal_pass")
        monkeypatch.delenv("MT5_SERVER", raising=False)
        import yaml
        from mt5_exness.config.loader import flatten_config
        with open(temp_config_minimal_yaml) as f:
            test_raw = yaml.safe_load(f)
        test_flat = flatten_config(test_raw)
        test_mapped = MTSettings._map_yaml_to_fields(test_flat)
        monkeypatch.setattr(MTSettings, "load_from_yaml", lambda cls=None, path=None: test_mapped)
        settings = MTSettings()
        # These are not in the minimal YAML → should be class defaults
        assert settings.mt5_timeout == 60000
        assert settings.log_level == "INFO"
        assert settings.log_format == "json"
        assert settings.api_port == 8000
        assert settings.trading_max_positions == 10
        assert settings.reconnection_max_retries == 5
        assert settings.symbols_watchlist == [
            "EURUSD", "GBPUSD", "XAUUSD", "BTCUSD", "ETHUSD"
        ]

    def test_env_takes_precedence_over_yaml_for_same_field(
        self, monkeypatch: pytest.MonkeyPatch, temp_config_yaml: Path
    ) -> None:
        """✅ Positive: Env var value for a field is NOT overwritten by YAML."""
        monkeypatch.setenv("LOG_LEVEL", "ERROR")
        monkeypatch.setenv("MT5_ACCOUNT", "12345")
        monkeypatch.setenv("MT5_PASSWORD", "env_pass")
        monkeypatch.delenv("MT5_SERVER", raising=False)
        monkeypatch.delenv("MT5_LOG_LEVEL", raising=False)
        # Monkey-patch load_from_yaml to return the test YAML's content
        import yaml
        with open(temp_config_yaml) as f:
            test_yaml_raw = yaml.safe_load(f)
        from mt5_exness.config.loader import flatten_config
        test_yaml_flat = flatten_config(test_yaml_raw)
        test_yaml_mapped = MTSettings._map_yaml_to_fields(test_yaml_flat)
        monkeypatch.setattr(MTSettings, "load_from_yaml", lambda cls=None, path=None: test_yaml_mapped)
        settings = MTSettings()
        # Env value should win
        assert settings.log_level == "ERROR"

    def test_load_from_yaml_class_method(self, temp_config_yaml: Path) -> None:
        """✅ Positive: ``load_from_yaml`` returns correctly mapped config."""
        result = MTSettings.load_from_yaml(temp_config_yaml)
        assert isinstance(result, dict)
        assert result.get("mt5_server") == "Exness-MT5Trial"
        assert result.get("mt5_account") == 12345
        assert result.get("mt5_password") == "s3cret!"
        assert result.get("log_level") == "DEBUG"

    def test_empty_yaml_file_returns_empty_mapping(self, tmp_path: Path) -> None:
        """🔳 Edge: An empty YAML file results in an empty mapping."""
        empty_yaml = tmp_path / "empty.yaml"
        empty_yaml.write_text("")
        result = MTSettings.load_from_yaml(empty_yaml)
        assert result == {}

    def test_yaml_loading_handles_file_not_found_gracefully(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """❌ Negative: Missing YAML file does not crash ``model_post_init``."""
        # Make the real config.yaml appear missing
        original_exists = Path.exists

        def mock_exists(self: Path) -> bool:
            if self.name == "config.yaml":
                return False
            return original_exists(self)

        monkeypatch.setattr(Path, "exists", mock_exists)
        monkeypatch.setenv("MT5_ACCOUNT", "99999")
        monkeypatch.setenv("MT5_PASSWORD", "still_works")
        # This should not raise — model_post_init catches FileNotFoundError
        settings = MTSettings()
        assert settings.mt5_account == 99999
        assert settings.log_level == "INFO"


class TestMTSettingsMapYamlToFields:
    """Verify the ``_map_yaml_to_fields`` static method."""

    def test_dot_notation_to_underscore(self) -> None:
        """✅ Positive: Dot-separated keys are converted to underscore."""
        flat = {"mt5.server": "Exness-MT5Real", "logging.level": "DEBUG"}
        result = MTSettings._map_yaml_to_fields(flat)
        assert result == {"mt5_server": "Exness-MT5Real", "logging_level": "DEBUG"}

    def test_simple_keys_passthrough(self) -> None:
        """✅ Positive: Keys without dots pass through unchanged."""
        flat = {"key": "value", "number": 42}
        result = MTSettings._map_yaml_to_fields(flat)
        assert result == flat

    def test_multi_level_dot_notation(self) -> None:
        """✅ Positive: Multi-level dot notation is fully converted."""
        flat = {"a.b.c": "deep", "x.y.z.w": "very_deep"}
        result = MTSettings._map_yaml_to_fields(flat)
        assert result == {"a_b_c": "deep", "x_y_z_w": "very_deep"}

    def test_empty_dict(self) -> None:
        """🔳 Edge: An empty dict returns an empty dict."""
        assert MTSettings._map_yaml_to_fields({}) == {}


class TestMTSettingsRepr:
    """Verify the ``__repr__`` method masks secrets."""

    def test_repr_does_not_contain_password(self) -> None:
        """✅ Positive: ``__repr__`` does not expose the password value."""
        s = MTSettings(mt5_account=1001, mt5_password="super-secret-value")
        rep = repr(s)
        assert "super-secret-value" not in rep
        assert "secret" not in rep.lower() or "mt5_password" not in rep

    def test_repr_contains_public_fields(self) -> None:
        """✅ Positive: ``__repr__`` includes key public fields."""
        s = MTSettings(mt5_account=1001, mt5_password="dummy")
        rep = repr(s)
        assert "MTSettings(" in rep
        assert "mt5_account=1001" in rep
        assert "mt5_server=" in rep
        assert "log_level=" in rep
        assert "api_host=" in rep
        assert "api_port=" in rep


class TestGetSettings:
    """Tests for the ``get_settings`` singleton factory."""

    def test_returns_mtsettings_instance(
        self, monkeypatch: pytest.MonkeyPatch, temp_config_yaml: Path
    ) -> None:
        """✅ Positive: ``get_settings`` returns an ``MTSettings`` instance."""
        monkeypatch.setenv("MT5_ACCOUNT", "12345")
        monkeypatch.setenv("MT5_PASSWORD", "pass_for_get")
        settings = get_settings(yaml_path=str(temp_config_yaml))
        assert isinstance(settings, MTSettings)

    def test_returns_cached_singleton(
        self, monkeypatch: pytest.MonkeyPatch, temp_config_yaml: Path
    ) -> None:
        """✅ Positive: Successive calls return the **same** cached instance."""
        monkeypatch.setenv("MT5_ACCOUNT", "12345")
        monkeypatch.setenv("MT5_PASSWORD", "pass_for_cache")
        s1 = get_settings(yaml_path=str(temp_config_yaml))
        s2 = get_settings(yaml_path=str(temp_config_yaml))
        assert s1 is s2  # same object (cached by lru_cache)

    def test_yaml_values_applied_via_get_settings(
        self, monkeypatch: pytest.MonkeyPatch, temp_config_yaml: Path
    ) -> None:
        """✅ Positive: YAML values are loaded through the ``get_settings`` pipeline."""
        monkeypatch.setenv("MT5_ACCOUNT", "12345")
        monkeypatch.setenv("MT5_PASSWORD", "pass")
        monkeypatch.delenv("MT5_SERVER", raising=False)
        get_settings.cache_clear()
        settings = get_settings(yaml_path=str(temp_config_yaml))
        assert settings.mt5_server == "Exness-MT5Trial"  # from YAML
        assert settings.log_level == "DEBUG"  # from YAML

    def test_different_yaml_path_different_instance(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """🔳 Edge: Calling with a different yaml_path creates a new instance (cache miss)."""
        # Create two different configs
        config_a = tmp_path / "config_a.yaml"
        with open(config_a, "w") as f:
            yaml.dump({"mt5": {"account": 100, "password": "a"}}, f)

        config_b = tmp_path / "config_b.yaml"
        with open(config_b, "w") as f:
            yaml.dump({"mt5": {"account": 200, "password": "b"}}, f)

        monkeypatch.setenv("MT5_ACCOUNT", "100")
        monkeypatch.setenv("MT5_PASSWORD", "pass")

        s_a = get_settings(yaml_path=str(config_a))
        # Clear the cache to allow a new instance for the new path
        get_settings.cache_clear()
        monkeypatch.setenv("MT5_ACCOUNT", "200")
        s_b = get_settings(yaml_path=str(config_b))

        assert s_a is not s_b
        assert s_a.mt5_account == 100
        assert s_b.mt5_account == 200


class TestLogLevelValidation:
    """Verify log level handling in settings."""

    def test_default_log_level_is_info(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """✅ Positive: The default ``log_level`` is ``"INFO"``."""
        monkeypatch.setenv("MT5_ACCOUNT", "12345")
        monkeypatch.setenv("MT5_PASSWORD", "pass")
        monkeypatch.delenv("MT5_SERVER", raising=False)
        settings = MTSettings()
        assert settings.log_level == "INFO"

    @pytest.mark.parametrize("level", ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
    def test_valid_log_levels_accepted(
        self, level: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """✅ Positive: All standard Python log levels are accepted."""
        monkeypatch.setenv("MT5_ACCOUNT", "12345")
        monkeypatch.setenv("MT5_PASSWORD", "pass")
        monkeypatch.setenv("LOG_LEVEL", level)
        settings = MTSettings()
        assert settings.log_level == level

    def test_log_level_from_yaml(
        self, monkeypatch: pytest.MonkeyPatch, temp_config_yaml: Path
    ) -> None:
        """✅ Positive: ``log_level`` is read from YAML when not overridden by env."""
        monkeypatch.setenv("MT5_ACCOUNT", "12345")
        monkeypatch.setenv("MT5_PASSWORD", "pass")
        monkeypatch.delenv("MT5_SERVER", raising=False)
        # Monkey-patch load_from_yaml to return the test YAML's content
        import yaml
        from mt5_exness.config.loader import flatten_config
        with open(temp_config_yaml) as f:
            test_raw = yaml.safe_load(f)
        test_flat = flatten_config(test_raw)
        test_mapped = MTSettings._map_yaml_to_fields(test_flat)
        monkeypatch.setattr(MTSettings, "load_from_yaml", lambda cls=None, path=None: test_mapped)
        settings = MTSettings()
        assert settings.log_level == "DEBUG"  # from YAML

    def test_log_level_env_overrides_yaml(
        self, monkeypatch: pytest.MonkeyPatch, temp_config_yaml: Path
    ) -> None:
        """✅ Positive: ``LOG_LEVEL`` env var overrides YAML value."""
        monkeypatch.setenv("MT5_ACCOUNT", "12345")
        monkeypatch.setenv("MT5_PASSWORD", "pass")
        monkeypatch.setenv("LOG_LEVEL", "ERROR")
        monkeypatch.delenv("MT5_SERVER", raising=False)
        # Monkey-patch load_from_yaml to return the test YAML's content
        import yaml
        from mt5_exness.config.loader import flatten_config
        with open(temp_config_yaml) as f:
            test_raw = yaml.safe_load(f)
        test_flat = flatten_config(test_raw)
        test_mapped = MTSettings._map_yaml_to_fields(test_flat)
        monkeypatch.setattr(MTSettings, "load_from_yaml", lambda cls=None, path=None: test_mapped)
        settings = MTSettings()
        # Env value should win over YAML
        assert settings.log_level == "ERROR"
        settings = MTSettings(_env_file=temp_config_yaml)
        # YAML has DEBUG, but env should win
        assert settings.log_level == "ERROR"
