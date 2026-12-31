"""Step 1: the Slack bot tokens are encrypted before they go in the database."""

import base64

import pytest

from prforge.config import settings

# Skipped until src/prforge/services/crypto.py exists
crypto = pytest.importorskip("prforge.services.crypto")

KEY = base64.urlsafe_b64encode(b"1" * 32).decode()
OTHER_KEY = base64.urlsafe_b64encode(b"2" * 32).decode()


@pytest.fixture(autouse=True)
def key(monkeypatch):
    # Fails if Settings has no token_encryption_key yet
    monkeypatch.setattr(settings, "token_encryption_key", KEY)


def test_encrypted_text_can_be_read_back():
    assert crypto.decrypt(crypto.encrypt("xoxb-secret")) == "xoxb-secret"


def test_encrypted_text_does_not_show_the_token():
    encrypted = crypto.encrypt("xoxb-secret")
    assert isinstance(encrypted, str)  # the database column is text, not bytes
    assert "xoxb-secret" not in encrypted


def test_another_key_cannot_read_it(monkeypatch):
    encrypted = crypto.encrypt("xoxb-secret")
    monkeypatch.setattr(settings, "token_encryption_key", OTHER_KEY)
    with pytest.raises(Exception):  # noqa: B017
        crypto.decrypt(encrypted)


def test_missing_key_is_a_clear_error(monkeypatch):
    monkeypatch.setattr(settings, "token_encryption_key", None)
    with pytest.raises(ValueError, match="TOKEN_ENCRYPTION_KEY"):
        crypto.encrypt("xoxb-secret")
