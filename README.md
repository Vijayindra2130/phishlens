# PhishLens

Check a link before you click it. PhishLens reads the site name letter by letter, gives it a phishing risk and shows which letters gave it away. It never opens the link.

**Try it live: https://phishlens-sigma.vercel.app**

![PhishLens rating sbi-kyc-update.online as high risk, with bars over each letter](docs/screenshot.png)

## What it does

- Rates a link as low risk, not sure or high risk, and explains why
- Shows each letter's effect on the score
- Spots names that imitate brands, such as `paypa1-secure.xyz`
- Never stores the links people check
- Has a JSON API with docs at `/docs`

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000. The trained model is included.

```bash
curl -X POST localhost:8000/check -H "Content-Type: application/json" -d '{"url": "paypa1-secure.xyz"}'
```

## Results

Tested on 39,326 links from the [PhiUSIIL dataset](https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset). Whole site families, such as everything under `web.app`, were kept out of training, so the test covers names the model had never seen.

| | 10 hand-made features | With letter groups (current) |
|---|---|---|
| Accuracy | 74.1% | **84.7%** |
| Phishing sites caught (recall) | 43.6% | **64.6%** |
| Safe sites wrongly flagged | 10.9% | **5.4%** |
| ROC AUC | 0.675 | **0.882** |

These numbers are for the model alone, without the known-site and look-alike rules.

## A data problem I found and fixed

My first model gave `youtube.com/watch?v=abc123` a risk of 100%.

![The first version rating a YouTube video as 100% risk](docs/before-fix.png)

The cause was the dataset: 0% of its safe links have anything after the site name, compared with 28% of its phishing links. The model had learned that any link to an inner page is phishing.

I removed every signal based on the path. On an easier split that kept only exact site names apart, accuracy fell from 83.0% to 76.3%, because part of the old score came from the shortcut. I then won accuracy back with letter groups from the site name, and added a test so the bug can't return.

## How it works

1. `app/features.py` takes the site name and drops `https://` and `www.`, which are also shortcuts in this dataset.
2. It measures 10 things, such as length, digits and hyphens, and finds every group of 2 to 4 letters.
3. `app/model.py` adds up the weights that logistic regression learned for them. Because the score is a plain sum, each letter's share can be shown exactly.
4. `app/brands.py` adds two rules: a short list of official sites, and a check for copied brand names.
5. `app/monitor.py` stores scores only, and `/stats` compares them with the test scores to detect drift.

`train.py` uses scikit-learn and saves the weights as JSON. The app needs only FastAPI, which keeps the deployment small.

## Train and test

```bash
pip install -r requirements-dev.txt
python -m pytest
python train.py --csv data/PhiUSIIL_Phishing_URL_Dataset.csv --phishing-value 0
```

Download the CSV from the dataset page into `data/` first. In this dataset, label `0` means phishing.

## Limits

- It misses about 35 of every 100 phishing sites. A low score is not proof that a link is safe.
- It judges the name only, not the page, its owner or its age.
- Honest pages on free hosting, such as `vercel.app`, often score high.
- All data comes from one dataset, so results on other links may be worse.
- On serverless hosting, `/stats` resets whenever the server restarts.

## Credits

- Data: Prasad, A. & Chandra, S. (2024). PhiUSIIL Phishing URL (Website). UCI Machine Learning Repository. https://doi.org/10.1016/j.cose.2023.103545
- Fonts: Atkinson Hyperlegible Next and Mono, under the SIL Open Font License
