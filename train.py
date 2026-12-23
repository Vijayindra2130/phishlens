"""Train the model and save it as JSON.

Real data:  python train.py --csv data/PhiUSIIL_Phishing_URL_Dataset.csv --phishing-value 0
Demo data:  python train.py --demo --out demo-model.json
"""
import argparse
import json
import random
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score, confusion_matrix, precision_score, recall_score, roc_auc_score,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import StandardScaler

from app.features import FEATURES, NGRAM_SIZES, extract, split_url
from app.model import MODEL_PATH, PhishingModel
from app.monitor import histogram


def demo_data(n: int = 2000) -> pd.DataFrame:
    """Made-up URLs, only for checking that the code runs."""
    rng = random.Random(42)
    names = ["maple", "river", "orbit", "cedar", "pixel", "lotus", "harbor", "summit"]
    bait = ["login", "verify", "secure", "account", "update", "kyc"]
    rows = []
    for i in range(n):
        name = rng.choice(names) + rng.choice(names) + str(rng.randint(1, 999))
        phishing = i % 2
        rows.append((f"{name}-{rng.choice(bait)}.example" if phishing else f"{name}.example", phishing))
    return pd.DataFrame(rows, columns=["url", "phishing"])


def csv_data(args) -> pd.DataFrame:
    raw = pd.read_csv(args.csv, usecols=[args.url_col, args.label_col]).dropna()
    labels = raw[args.label_col].astype(str).str.strip()
    data = pd.DataFrame({
        "url": raw[args.url_col].astype(str),
        "phishing": (labels == args.phishing_value).astype(int),
    })
    if data["phishing"].nunique() < 2:
        raise SystemExit(f"Need both classes. Labels found: {sorted(labels.unique())[:10]}")
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true")
    source.add_argument("--csv")
    parser.add_argument("--url-col", default="URL")
    parser.add_argument("--label-col", default="label")
    parser.add_argument("--phishing-value", default="1", help="label that means phishing")
    parser.add_argument("--out", type=Path, default=MODEL_PATH)
    args = parser.parse_args()

    data = (demo_data() if args.demo else csv_data(args)).drop_duplicates("url")
    urls, rows, labels, hosts = [], [], [], []
    for url, label in zip(data["url"], data["phishing"]):
        try:
            row, host = extract(url), split_url(url)[0]
        except ValueError:
            continue
        urls.append(url)
        rows.append(row)
        labels.append(label)
        hosts.append(host)
    X, y, hosts = pd.DataFrame(rows, columns=FEATURES), np.array(labels), np.array(hosts, dtype=object)
    print("Average feature value (0 = safe, 1 = phishing)")
    print(X.groupby(y).mean().T.round(2).to_string())

    # Keep whole site families (everything under web.app, say) on one side of
    # the split, so the test measures names the model has never seen.
    families = hosts if args.demo else [".".join(h.split(".")[-2:]) for h in hosts]
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    train, test = next(splitter.split(X, y, families))

    scaler = StandardScaler().fit(X.iloc[train])
    vectorizer = CountVectorizer(
        analyzer="char", ngram_range=(NGRAM_SIZES[0], NGRAM_SIZES[-1]),
        binary=True, min_df=20, max_features=20000,
    )
    marked = np.array([f"^{h}$" for h in hosts], dtype=object)
    vectorizer.fit(marked[train])

    def matrix(index):
        return hstack([
            csr_matrix(scaler.transform(X.iloc[index])), vectorizer.transform(marked[index]),
        ]).tocsr()

    classifier = LogisticRegression(
        C=0.03, class_weight="balanced", solver="liblinear", max_iter=300,
    ).fit(matrix(train), y[train])
    scores = classifier.predict_proba(matrix(test))[:, 1]
    predicted, truth = scores >= 0.5, y[test]

    metrics = {
        "accuracy": accuracy_score(truth, predicted),
        "precision": precision_score(truth, predicted),
        "recall": recall_score(truth, predicted),
        "false_alarm_rate": predicted[truth == 0].mean(),
        "roc_auc": roc_auc_score(truth, scores),
    }
    meta = {
        "demo": args.demo,
        "trained_on": len(train),
        "tested_on": len(test),
        "metrics": {name: round(float(value), 4) for name, value in metrics.items()},
        "score_histogram": [round(x, 4) for x in histogram(scores)],
    }
    weights = classifier.coef_[0]
    names = vectorizer.get_feature_names_out()
    model = {
        "meta": meta,
        "intercept": round(float(classifier.intercept_[0]), 6),
        "features": [
            {"name": n, "weight": float(w), "mean": float(m), "scale": float(s)}
            for n, w, m, s in zip(FEATURES, weights, scaler.mean_, scaler.scale_)
        ],
        "ngrams": {
            str(n): round(float(w), 4)
            for n, w in zip(names, weights[len(FEATURES):]) if abs(w) >= 0.0001
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(model, separators=(",", ":")))

    # The app scores without scikit-learn, so check that both agree.
    saved = PhishingModel(args.out)
    gap = max(abs(saved.score(urls[i]) - s) for i, s in zip(test[:2000], scores[:2000]))
    if gap > 0.01:
        raise SystemExit(f"Saved model disagrees with scikit-learn by {gap:.3f}")

    print("\nConfusion matrix:\n", confusion_matrix(truth, predicted))
    print(json.dumps(meta, indent=2))
    print(f"\nSaved {args.out}. Largest gap to scikit-learn: {gap:.5f}")
    if args.demo:
        print("DEMO DATA: do not quote these numbers.")


if __name__ == "__main__":
    main()
