# 🌿 MindTrace — Mental Health Tracker

A privacy-first mental health journaling app with NLP-powered sentiment classification.

---

## ⚡ Quick Start

### 1. Install dependencies
```bash
cd mental_health_tracker
pip install -r requirements.txt
```

> **Note on PyTorch**: If you want a lighter install (CPU only), replace `torch==2.3.1` in requirements.txt with:
> ```
> torch==2.3.1+cpu --extra-index-url https://download.pytorch.org/whl/cpu
> ```

### 2. Run the app
```bash
python app.py
```

### 3. Open in browser
```
http://localhost:5000
```

---

## 📁 File Structure

```
mental_health_tracker/
├── app.py                    # Flask backend + NLP classifier
├── requirements.txt          # Python dependencies
├── README.md
└── templates/
    ├── login.html            # Auth page (register / sign in)
    └── dashboard.html        # Main dashboard (chart, journal, history)
```

---

## 🧠 NLP Model

The app uses a **two-tier classification approach**:

1. **Keyword Override** — hard-coded severe/mild distress keywords always take priority (catches phrases like "want to die", "hopeless", etc.)
2. **DistilBERT SST-2** — HuggingFace `distilbert-base-uncased-finetuned-sst-2-english` for nuanced sentiment, mapped to 3 tiers:
   - 🟢 **Normal** — positive/neutral sentiment
   - 🟡 **Mild Distress** — moderate negative sentiment
   - 🔴 **Severe Distress** — strongly negative + keyword hits

The model auto-downloads on first use (~260 MB). If transformers is unavailable, it falls back to pure keyword matching.

---

## ✨ Features

| Feature | Details |
|---|---|
| Anonymous auth | Username-only, no email/password needed |
| Journal entries | Write, edit, delete with auto-date stamp |
| NLP analysis | Classifies each entry on save |
| Mood chart | Chart.js line chart with color-coded points |
| Alert system | Banner + crisis helplines if 3+ severe in 7 days |
| Sample data | 7 pre-seeded entries so the chart shows immediately |
| Delete all | One-click data wipe |

---

## ⚕ Ethical Safeguards

- **Not a medical device** — clear disclaimer on every page
- **No persistent storage** — data lives in server RAM only (wiped on restart)
- **No data sharing** — nothing is sent to third parties
- **Crisis resources** — iCall, AASRA, Vandrevala Foundation numbers shown in alerts
- **Delete anytime** — full data deletion available

---

## 🚨 Crisis Helplines (India)

| Organisation | Number |
|---|---|
| iCall (TISS) | 9152987821 |
| AASRA | 9820466627 |
| Vandrevala Foundation | 1860-266-2345 (24/7) |
| Snehi | 044-24640050 |

---

## 🔧 Customisation

**Swap the model**: In `app.py`, change the `model=` argument in `get_classifier()` to any HuggingFace text-classification model.

**Persistent storage**: Replace the `USERS`/`ENTRIES` dicts with a SQLite database (Flask-SQLAlchemy) for persistence across restarts.

**Fine-tuning**: To fine-tune on a mental health dataset (e.g., CLPsych, DAIC-WOZ), replace the pipeline with a custom trained model checkpoint.
