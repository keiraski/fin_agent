"""Unit-тесты инструмента convert_currency (внешние API замоканы)."""

from unittest.mock import MagicMock, patch

import pytest
import requests

from app import tools


def _response(status_code=200, payload=None):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = payload or {}
    resp.raise_for_status.side_effect = (
        None if status_code == 200 else requests.HTTPError(f"HTTP {status_code}")
    )
    return resp


def test_convert_via_frankfurter():
    payload = {"amount": 10.0, "base": "USD", "rates": {"EUR": 9.2}}
    with patch.object(tools.requests, "get", return_value=_response(payload=payload)) as m:
        assert tools.convert(10, "USD", "EUR") == 9.2
    assert m.call_count == 1  # резервный API не вызывался


def test_same_currency_skips_api():
    with patch.object(tools.requests, "get") as m:
        assert tools.convert(150, "RUB", "RUB") == 150.0
    m.assert_not_called()


def test_fallback_api_used_when_frankfurter_lacks_currency():
    frankfurter = _response(status_code=404)                       # RUB не поддерживается
    fallback = _response(payload={"rates": {"RUB": 90.0}})         # резервный источник
    with patch.object(tools.requests, "get", side_effect=[frankfurter, fallback]):
        assert tools.convert(10, "USD", "RUB") == 900.0


def test_error_when_all_apis_unavailable():
    with patch.object(
        tools.requests, "get",
        side_effect=requests.ConnectionError("network down"),
    ):
        with pytest.raises(tools.ToolError):
            tools.convert(10, "USD", "RUB")


def test_negative_amount_raises():
    with pytest.raises(tools.ToolError):
        tools.convert(-5, "USD", "EUR")


def test_langchain_tool_reports_error_string_instead_of_raising():
    with patch.object(
        tools.requests, "get",
        side_effect=requests.ConnectionError("network down"),
    ):
        result = tools.convert_currency.invoke(
            {"amount": 10, "from_currency": "USD", "to_currency": "RUB"}
        )
    assert result.startswith("ERROR:")  # агент увидит честное сообщение об ошибке
