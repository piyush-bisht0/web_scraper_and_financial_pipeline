"""Storage utilities for CSV/JSON output with validation."""
import pandas as pd
from pathlib import Path
from datetime import datetime
from typing import Optional


def save_to_csv(df: pd.DataFrame, output_dir: str, prefix: str = "financial_news") -> Optional[Path]:
    """Save DataFrame to CSV with timestamp."""
    if df.empty:
        print("Skipping save: DataFrame is empty")
        return None
    
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = output_path / f"{prefix}_{timestamp}.csv"
    
    df.to_csv(filename, index=False, encoding="utf-8")
    print(f"Saved {len(df)} records to {filename}")
    
    return filename


def save_to_json(df: pd.DataFrame, output_dir: str, prefix: str = "financial_news") -> Optional[Path]:
    """Save DataFrame to JSON with timestamp."""
    if df.empty:
        print("Skipping save: DataFrame is empty")
        return None
    
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = output_path / f"{prefix}_{timestamp}.json"
    
    df.to_json(filename, orient="records", indent=2, force_ascii=False)
    print(f"Saved {len(df)} records to {filename}")
    
    return filename


def append_to_master(df: pd.DataFrame, output_dir: str, master_file: str = "master_news.csv") -> Path:
    """Append new records to master CSV, deduplicating by URL."""
    if df.empty:
        print("Skipping append: DataFrame is empty")
        return None
    
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    master_path = output_path / master_file
    
    if master_path.exists():
        master_df = pd.read_csv(master_path)
        combined = pd.concat([master_df, df], ignore_index=True)
        combined = combined.drop_duplicates(subset=["url"], keep="last")
    else:
        combined = df
    
    combined.to_csv(master_path, index=False, encoding="utf-8")
    print(f"Master file updated: {len(combined)} total records")
    
    return master_path
