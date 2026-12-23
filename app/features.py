"""Turn a URL into numbers. The URL is only parsed, never opened.

Only the site name is scored. In the training data no safe URL has a path, so
path features taught an earlier model that every link to an inner page is
phishing.
"""
import ipaddress
import math
import re
from collections import Counter
from urllib.parse import urlsplit

SUSPICIOUS_WORDS = (
    "login", "signin", "verify", "secure", "account", "update",
    "confirm", "password", "wallet", "bonus", "kyc", "suspend",
)
SHORTENERS = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "is.gd", "ow.ly", "cutt.ly"}
FEATURES = [
    "host_length", "subdomains", "hyphens_in_host", "digits_in_host",
    "host_entropy", "is_ip", "has_at", "has_punycode", "is_shortener",
    "suspicious_words",
]
NGRAM_SIZES = (2, 3, 4)


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def _entropy(text: str) -> float:
    total = len(text)
    return -sum(n / total * math.log2(n / total) for n in Counter(text).values())


def split_url(url: str) -> tuple[str, bool]:
    """Return the site name and whether something sits before an @ sign.

    The scheme and "www." are dropped: every safe URL in the training data has
    both, so the model would use them as shortcuts. Raises ValueError when the
    text is not a usable URL.
    """
    clean = re.sub(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", "", url.strip())
    parts = urlsplit("//" + clean)
    host = (parts.hostname or "").lower().rstrip(".")
    host = re.sub(r"^www\.(?=.*\.)", "", host)
    usable = "." in host and ".." not in host and not host.startswith(".")
    if not host or re.search(r"\s", clean) or not (usable or _is_ip(host)):
        raise ValueError("That doesn't look like a web address. Try something like example.com")
    return host, "@" in parts.netloc


def extract(url: str) -> dict[str, float]:
    host, has_at = split_url(url)
    ip = _is_ip(host)
    values = {
        "host_length": len(host),
        "subdomains": 0 if ip else max(host.count(".") - 1, 0),
        "hyphens_in_host": host.count("-"),
        "digits_in_host": 0 if ip else sum(c.isdigit() for c in host),
        "host_entropy": _entropy(host),
        "is_ip": ip,
        "has_at": has_at,
        "has_punycode": "xn--" in host or not host.isascii(),
        "is_shortener": host in SHORTENERS,
        "suspicious_words": sum(word in host for word in SUSPICIOUS_WORDS),
    }
    return {name: float(values[name]) for name in FEATURES}


def ngrams(host: str) -> list[tuple[str, int]]:
    """Short letter groups and where they start. ^ and $ mark the two ends."""
    text = f"^{host}$"
    return [
        (text[i:i + size], i)
        for size in NGRAM_SIZES
        for i in range(len(text) - size + 1)
    ]
