import pytest


@pytest.mark.django_db
def test_health(client):
    """基础健康检查：/api/health/ 返回 200 且包含关键字段"""
    resp = client.get("/api/health/")
    assert resp.status_code == 200
    data = resp.json()
    assert data.get("ok") is True
    assert data.get("service") == "finlab-api"


@pytest.mark.django_db
def test_timeseries_missing_symbol(client):
    """查询不存在的 symbol 时，应返回 404 和明确的错误信息"""
    symbol = "__TEST_SYMBOL_SHOULD_NOT_EXIST__"
    resp = client.get("/api/timeseries/", {"symbol": symbol})
    assert resp.status_code == 404
    data = resp.json()
    assert "error" in data
    assert symbol in data["error"]


@pytest.mark.django_db
def test_correlation_missing_symbols(client):
    """相关性分析中全部 symbol 不存在时，应返回 404 并给出 missing_symbols 列表"""
    symbols = ["__TEST_SYMBOL_A__", "__TEST_SYMBOL_B__"]
    payload = {"symbols": symbols}
    resp = client.post("/api/metrics/correlation/", payload, content_type="application/json")
    assert resp.status_code == 404
    data = resp.json()
    assert "missing_symbols" in data
    assert set(data["missing_symbols"]) == set(symbols)
