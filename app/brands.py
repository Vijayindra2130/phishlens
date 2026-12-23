"""Two simple rules that run beside the model: known sites and look-alikes."""
import re

# Every address under these domains is run by the brand itself.
OWNED_DOMAINS = {
    "amazon.com", "amazon.in", "apple.com", "facebook.com", "flipkart.com",
    "github.com", "hdfcbank.com", "icicibank.com", "instagram.com", "irctc.co.in",
    "linkedin.com", "microsoft.com", "microsoftonline.com", "netflix.com",
    "onlinesbi.sbi", "paypal.com", "paytm.com", "phonepe.com", "python.org",
    "whatsapp.com", "wikipedia.org", "youtube.com",
}
# Google also hosts pages made by anyone (sites, docs, forms), so list exact names.
OWNED_HOSTS = {"google.com", "accounts.google.com", "mail.google.com", "myaccount.google.com"}

BRANDS = {
    "amazon", "facebook", "flipkart", "google", "hdfcbank", "icicibank",
    "instagram", "irctc", "linkedin", "microsoft", "netflix", "onlinesbi",
    "paypal", "paytm", "phonepe", "whatsapp", "youtube",
}
SWAPS = str.maketrans("013457", "oleast")
SECOND_LEVEL = {"co", "com", "net", "org", "gov", "ac", "edu"}


def is_known_site(host: str) -> bool:
    return host in OWNED_HOSTS or any(
        host == domain or host.endswith("." + domain) for domain in OWNED_DOMAINS
    )


def _main_label(labels: list[str]) -> int:
    """Position of the registered name: 'amazon' in amazon.co.uk."""
    if len(labels) > 2 and labels[-2] in SECOND_LEVEL and len(labels[-1]) == 2:
        return len(labels) - 3
    return max(len(labels) - 2, 0)


def copied_brand(host: str) -> str | None:
    """Name the brand a site name imitates, or None.

    amazon.de is left alone because it may be the brand's own regional site.
    """
    if is_known_site(host):
        return None
    labels = host.split(".")
    main = _main_label(labels)
    for position, label in enumerate(labels[:-1]):
        if position == main and label in BRANDS:
            continue
        for word in re.split(r"[-_]", label):
            plain = word.translate(SWAPS)
            if plain in BRANDS:
                return plain
    return None
