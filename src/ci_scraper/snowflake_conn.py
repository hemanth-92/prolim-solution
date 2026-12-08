"""Snowflake connection from environment variables (see .env).

Key-pair (JWT) auth is used when SNOWFLAKE_PRIVATE_KEY_PATH is set; otherwise
SNOWFLAKE_PASSWORD. The private key file is never read into logs or errors.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ci_scraper.errors import ScraperError


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name, default)
    return value.strip() if isinstance(value, str) and value.strip() else default


def connection_params() -> dict[str, Any]:
    account, user = _env("SNOWFLAKE_ACCOUNT"), _env("SNOWFLAKE_USER")
    if not account or not user:
        raise ScraperError("SNOWFLAKE_ACCOUNT and SNOWFLAKE_USER must be set (see .env)")

    params: dict[str, Any] = {"account": account, "user": user, "login_timeout": 60}
    key_path = _env("SNOWFLAKE_PRIVATE_KEY_PATH")
    if key_path:
        path = Path(key_path).expanduser()
        if not path.is_file():
            raise ScraperError(f"Private key not found: {path.resolve()}")
        params["authenticator"] = "SNOWFLAKE_JWT"
        params["private_key_file"] = str(path)
        passphrase = _env("SNOWFLAKE_PRIVATE_KEY_PASSPHRASE")
        if passphrase:
            params["private_key_file_pwd"] = passphrase
    elif _env("SNOWFLAKE_PASSWORD"):
        params["password"] = _env("SNOWFLAKE_PASSWORD")
    else:
        raise ScraperError("Set SNOWFLAKE_PRIVATE_KEY_PATH (preferred) or SNOWFLAKE_PASSWORD")

    for key, var in (("role", "SNOWFLAKE_ROLE"), ("warehouse", "SNOWFLAKE_WAREHOUSE"),
                     ("database", "SNOWFLAKE_DATABASE"), ("schema", "SNOWFLAKE_SCHEMA")):
        if _env(var):
            params[key] = _env(var)
    return params


def connect(**overrides: Any):
    try:
        import snowflake.connector
    except ImportError as e:
        raise ScraperError(
            "snowflake-connector-python is not installed: pip install -e .[snowflake]"
        ) from e
    # The connector otherwise probes cloud metadata at login (AWS IMDS, STS with any local
    # ~/.aws profile, ...) to report the client platform. We never run on a cloud VM that
    # needs it, it logs credential ids and adds IMDS timeouts, so turn it off.
    os.environ.setdefault("SNOWFLAKE_DISABLE_PLATFORM_DETECTION", "true")
    params = connection_params()
    params.update(overrides)
    return snowflake.connector.connect(**params)
