from __future__ import annotations

import os


SERVICE_NAME = os.getenv("FITNESS_PUBLIC_KEYRING_SERVICE", "fitness-tracker-public")
KEY_NAME = "openai-compatible-api-key"


def _config_key_name(config_id: int) -> str:
    return f"openai-compatible-api-key-config-{config_id}"


def get_api_key() -> str | None:
    try:
        import keyring

        return keyring.get_password(SERVICE_NAME, KEY_NAME)
    except Exception:
        return None


def set_api_key(value: str) -> None:
    import keyring

    if value:
        keyring.set_password(SERVICE_NAME, KEY_NAME, value)
    else:
        try:
            keyring.delete_password(SERVICE_NAME, KEY_NAME)
        except Exception:
            pass


def get_config_api_key(config_id: int) -> str | None:
    try:
        import keyring

        return keyring.get_password(SERVICE_NAME, _config_key_name(config_id))
    except Exception:
        return None


def set_config_api_key(config_id: int, value: str) -> None:
    import keyring

    key_name = _config_key_name(config_id)
    if value:
        keyring.set_password(SERVICE_NAME, key_name, value)
    else:
        try:
            keyring.delete_password(SERVICE_NAME, key_name)
        except Exception:
            pass
