import pytest

from app.config import normalize_database_url


@pytest.mark.parametrize(
    "input_url,expected",
    [
        ("postgres://user:pass@host:5432/db", "postgresql://user:pass@host:5432/db"),
        ("postgresql://user:pass@host:5432/db", "postgresql://user:pass@host:5432/db"),  # already correct -- unchanged
        ("sqlite:///./pricing_platform.db", "sqlite:///./pricing_platform.db"),  # unaffected
    ],
)
def test_normalize_database_url(input_url, expected):
    assert normalize_database_url(input_url) == expected
