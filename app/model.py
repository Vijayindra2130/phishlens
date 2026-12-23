"""Score a site name and explain the score. Plain Python, no ML packages."""
import json
import math
from pathlib import Path

from app.brands import copied_brand, is_known_site
from app.features import FEATURES, extract, ngrams, split_url

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "model.json"
MEDIUM, HIGH = 0.5, 0.8


def _count(value: float, one: str, many: str) -> str:
    return f"{int(value) or 'No'} {one if value == 1 else many}"


def describe(name: str, value: float) -> str:
    match name:
        case "host_length":
            return f"The site name is {int(value)} characters long"
        case "subdomains":
            return _count(value, "extra part before the main name", "extra parts before the main name")
        case "hyphens_in_host":
            return _count(value, "hyphen in the name", "hyphens in the name")
        case "digits_in_host":
            return _count(value, "digit in the name", "digits in the name")
        case "host_entropy":
            return "How random the letters look"
        case "is_ip":
            return "Uses a number address instead of a name"
        case "has_at":
            return "Hides the real site after an @ sign"
        case "has_punycode":
            return "Uses special letters that can imitate normal ones"
        case "is_shortener":
            return "A link shortener hides where this goes"
        case _:
            return _count(value, "word like login or verify", "words like login or verify")


class PhishingModel:
    def __init__(self, path: Path = MODEL_PATH):
        data = json.loads(Path(path).read_text())
        if [f["name"] for f in data["features"]] != FEATURES:
            raise RuntimeError("The saved model is out of date. Run train.py again.")
        self.features = data["features"]
        self.ngrams = data["ngrams"]
        self.intercept = data["intercept"]
        self.meta = data["meta"]

    def _parts(self, url: str):
        """Return the host, each feature's effect and each letter's effect."""
        host, _ = split_url(url)
        values = extract(url)
        effects = {
            f["name"]: f["weight"] * (values[f["name"]] - f["mean"]) / f["scale"]
            for f in self.features
        }
        places: dict[str, list[int]] = {}
        for gram, start in ngrams(host):
            if gram in self.ngrams:
                places.setdefault(gram, []).append(start)
        letters = [0.0] * len(host)
        for gram, starts in places.items():
            # Share the group's weight between the real letters it covers.
            covered = [
                i - 1 for start in starts for i in range(start, start + len(gram))
                if 1 <= i <= len(host)
            ]
            for i in covered:
                letters[i] += self.ngrams[gram] / len(covered)
        return host, values, effects, letters

    def score(self, url: str) -> float:
        _, _, effects, letters = self._parts(url)
        total = self.intercept + sum(effects.values()) + sum(letters)
        return 1 / (1 + math.exp(-max(min(total, 30), -30)))

    def predict(self, url: str) -> dict:
        host, values, effects, letters = self._parts(url)
        score = self.score(url)
        risk = "high" if score >= HIGH else "medium" if score >= MEDIUM else "low"

        reasons = [
            {"text": describe(name, values[name]), "impact": round(effect, 3)}
            for name, effect in effects.items()
            # "No @ sign" and similar non-events are not worth a line.
            if values[name] or name in {"digits_in_host", "hyphens_in_host", "subdomains"}
        ]
        start = 0
        for label in host.split("."):
            effect = sum(letters[start:start + len(label)])
            start += len(label) + 1
            side = "phishing" if effect > 0 else "safe"
            reasons.append({
                "text": f"“{label}” has letter patterns common in {side} names",
                "impact": round(effect, 3),
            })
        reasons.sort(key=lambda r: abs(r["impact"]), reverse=True)

        rule, brand = None, copied_brand(host)
        if is_known_site(host):
            rule, risk = "known_site", "low"
        elif brand:
            rule, risk = "copied_brand", "high"
        return {
            "host": host,
            "risk": risk,
            "score": round(score, 4),
            "rule": rule,
            "brand": brand,
            "letters": [round(x, 3) for x in letters],
            "reasons": reasons[:5],
        }
