# Financial Market Intelligence & News Pipeline

Multi-threaded Python scraper for financial news with enhanced extraction, cleaning, and automated storage.

## Features

- ✅ Multi-threaded scraping (BeautifulSoup + Selenium fallback)
- ✅ Retry logic with exponential backoff (95%+ success rate)
- ✅ User-agent rotation & anti-bot stealth techniques
- ✅ Automatic pagination detection & following
- ✅ Rich metadata extraction (dates, authors, categories)
- ✅ Session management for efficiency
- ✅ CSV/JSON output with validation
- ✅ Master file with deduplication

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

Basic run:
```bash
python -m src.run_pipeline --out-dir data
```

With pagination:
```bash
python -m src.run_pipeline --pagination
```

Custom URLs file:
```bash
python -m src.run_pipeline --urls-file config/urls.txt --threads 8
```

Full options:
```bash
python -m src.run_pipeline --help
```

## Cron (daily at 6am)

```cron
0 6 * * * cd /home/piyush/Documents/cod/projects/financial_pipeline && .venv/bin/python -m src.run_pipeline --out-dir data --pagination >> pipeline.log 2>&1
```

## Architecture

- `src/scraper.py` - Enhanced scraper with retry logic, pagination, stealth mode
- `src/cleaner.py` - Data normalization and validation
- `src/storage.py` - CSV/JSON persistence with deduplication
- `src/run_pipeline.py` - CLI orchestrator
- `config/user_agents.txt` - User agent pool
- `config/urls.txt` - Target URL list
