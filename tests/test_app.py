"""Run with: python -m pytest"""
import os
import tempfile

os.environ["PHISHLENS_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")

import pytest
from fastapi.testclient import TestClient

from app.brands import copied_brand, is_known_site
from app.features import extract, split_url
from app.main import app, model
from app.monitor import histogram, psi

client = TestClient(app)


def check(url):
    response = client.post("/check", json={"url": url})
    assert response.status_code == 200, response.text
    return response.json()


def test_scheme_www_and_path_do_not_change_the_score():
    """Regression: every link to an inner page used to score 100%."""
    home = model.score("stackoverflow.com")
    assert model.score("https://www.stackoverflow.com/login?next=%2Fverify") == home


def test_risky_signs_are_found():
    assert extract("http://192.168.1.1/login")["is_ip"] == 1
    assert extract("http://bank.com@evil.example/")["has_at"] == 1
    assert extract("https://bit.ly/abc")["is_shortener"] == 1
    assert extract("https://xn--pypal-4ve.com")["has_punycode"] == 1


@pytest.mark.parametrize("bad", ["hello", "not a url.com", "http://[broken", "a..com", "https://"])
def test_bad_urls_are_rejected(bad):
    with pytest.raises(ValueError):
        split_url(bad)
    assert client.post("/check", json={"url": bad}).status_code == 422


@pytest.mark.parametrize("host, brand", [
    ("paypa1-secure.xyz", "paypal"),
    ("paypal.com.evil.xyz", "paypal"),
    ("amaz0n.com", "amazon"),
    ("amazon.de", None),
    ("amazon.co.uk", None),
    ("pineapple.com", None),
    ("www.netflix.com", None),
])
def test_copied_brands(host, brand):
    assert copied_brand(split_url(host)[0]) == brand


def test_known_sites_need_an_exact_domain():
    assert is_known_site("login.microsoftonline.com")
    assert not is_known_site("notpaypal.com")
    assert not is_known_site("sites.google.com")
    assert check("https://youtube.com@evil.example")["rule"] != "known_site"


def test_check_explains_itself():
    body = check("sbi-kyc-update.online")
    assert body["risk"] == "high"
    assert len(body["letters"]) == len(body["host"])
    assert body["reasons"]
    assert check("stackoverflow.com")["risk"] == "low"


def test_pages_and_stats():
    before = client.get("/stats").json()["checked"]
    check("example.com")
    assert client.get("/stats").json()["checked"] == before + 1
    for path in ("/", "/health", "/static/app.js", "/static/style.css", "/static/fonts/mono.woff2"):
        assert client.get(path).status_code == 200


def test_drift_measure():
    low, high = histogram([0.05] * 100), histogram([0.95] * 100)
    assert psi(low, low) == 0
    assert psi(low, high) > 0.2
