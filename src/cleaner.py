"""Data cleaning and normalization pipeline."""
import pandas as pd
import re
from datetime import datetime
from typing import List, Dict


def clean_text(text: str) -> str:
    """Clean and normalize text content."""
    if not text:
        return ""
    
    # Remove extra whitespace
    text = re.sub(r'\s+', ' ', text)
    
    # Remove special characters but keep basic punctuation
    text = re.sub(r'[^\w\s.,!?-]', '', text)
    
    return text.strip()


def normalize_url(url: str) -> str:
    """Normalize URL format."""
    if not url:
        return ""
    
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        return ""
    
    return url


def clean_articles(articles: List[Dict[str, str]]) -> pd.DataFrame:
    """Clean and normalize article data into a DataFrame."""
    if not articles:
        return pd.DataFrame(columns=[
            "title", "url", "source_url", "snippet", 
            "published_date", "author", "category", "scraped_at"
        ])
    
    df = pd.DataFrame(articles)
    
    # Ensure all columns exist
    for col in ["published_date", "author", "category"]:
        if col not in df.columns:
            df[col] = ""
    
    # Clean text fields
    df["title"] = df["title"].apply(clean_text)
    df["snippet"] = df["snippet"].apply(clean_text)
    df["author"] = df["author"].apply(clean_text)
    df["category"] = df["category"].apply(clean_text)
    
    # Normalize URLs
    df["url"] = df["url"].apply(normalize_url)
    df["source_url"] = df["source_url"].apply(normalize_url)
    
    # Add timestamp
    df["scraped_at"] = datetime.now().isoformat()
    
    # Remove duplicates
    df = df.drop_duplicates(subset=["title", "url"], keep="first")
    
    # Remove rows with empty required fields
    df = df[df["title"].str.len() > 0]
    df = df[df["url"].str.len() > 0]
    
    # Reorder columns
    column_order = [
        "title", "url", "source_url", "snippet",
        "published_date", "author", "category", "scraped_at"
    ]
    df = df[column_order]
    
    # Reset index
    df = df.reset_index(drop=True)
    
    return df


def validate_dataframe(df: pd.DataFrame) -> bool:
    """Validate DataFrame has required columns and data."""
    required_cols = ["title", "url", "source_url", "snippet", "scraped_at"]
    optional_cols = ["published_date", "author", "category"]
    
    if df.empty:
        print("Warning: DataFrame is empty")
        return False
    
    if not all(col in df.columns for col in required_cols):
        print("Error: Missing required columns")
        return False
    
    if df["title"].isna().any() or df["url"].isna().any():
        print("Warning: Found null values in required fields")
        return False
    
    # Report on optional field coverage
    metadata_coverage = {}
    for col in optional_cols:
        if col in df.columns:
            filled = (df[col].str.len() > 0).sum()
            metadata_coverage[col] = f"{filled}/{len(df)}"
    
    print(f"Validation passed: {len(df)} records")
    if metadata_coverage:
        print(f"  Metadata coverage: {metadata_coverage}")
    return True
