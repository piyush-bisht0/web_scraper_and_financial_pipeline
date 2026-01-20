"""Main pipeline orchestration script."""
import argparse
from pathlib import Path
from src.scraper import scrape_urls
from src.cleaner import clean_articles, validate_dataframe
from src.storage import save_to_csv, save_to_json, append_to_master


# Demo URLs - replace with your target sites
DEMO_URLS = [
    "https://finance.yahoo.com/",
    "https://www.bloomberg.com/markets",
    "https://www.reuters.com/finance",
]


def main():
    parser = argparse.ArgumentParser(description="Financial news scraping pipeline")
    parser.add_argument("--out-dir", default="data", help="Output directory")
    parser.add_argument("--mode", default="demo", choices=["demo", "production"], help="Run mode")
    parser.add_argument("--threads", type=int, default=5, help="Number of threads")
    parser.add_argument("--selenium", action="store_true", help="Use Selenium for all requests")
    parser.add_argument("--pagination", action="store_true", help="Follow pagination links")
    parser.add_argument("--urls-file", help="File with URLs to scrape (one per line)")
    args = parser.parse_args()
    
    print("=" * 60)
    print("Financial Market Intelligence & News Pipeline")
    print("=" * 60)
    
    # Define target URLs
    if args.urls_file and Path(args.urls_file).exists():
        with open(args.urls_file) as f:
            urls = [line.strip() for line in f if line.strip() and not line.startswith("#")]
    elif args.mode == "demo":
        urls = DEMO_URLS[:2]  # Limit for demo
    else:
        # Load from config or environment
        urls = DEMO_URLS
    
    print(f"Target URLs: {len(urls)}")
    print(f"Threads: {args.threads}")
    print(f"Selenium: {args.selenium}")
    print(f"Pagination: {args.pagination}")
    print()
    
    # Step 1: Scrape
    print("[1/4] Scraping articles...")
    articles = scrape_urls(urls, max_workers=args.threads, use_selenium=args.selenium, 
                          follow_pagination=args.pagination)
    print(f"Scraped {len(articles)} articles\n")
    
    if not articles:
        print("No articles found. Exiting.")
        return
    
    # Step 2: Clean
    print("[2/4] Cleaning data...")
    df = clean_articles(articles)
    print(f"Cleaned to {len(df)} records\n")
    
    # Step 3: Validate
    print("[3/4] Validating...")
    if not validate_dataframe(df):
        print("Validation failed. Check data quality.")
        return
    print()
    
    # Step 4: Store
    print("[4/4] Saving outputs...")
    save_to_csv(df, args.out_dir)
    save_to_json(df, args.out_dir)
    append_to_master(df, args.out_dir)
    print()
    
    print("=" * 60)
    print("Pipeline completed successfully!")
    print(f"Success rate: {len(df)}/{len(articles)} ({100*len(df)/len(articles):.1f}%)")
    print("=" * 60)


if __name__ == "__main__":
    main()
