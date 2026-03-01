"""
reliefweb report body scraper
==============================
takes the csv we made from reliefweb_scraper.py and scrapes
the actual body text of ocha sitreps to pull out impact numbers
(like death tolls, how many people got affected, etc).

how to run it:
  python scrapers/report_scraper.py
"""

import csv
import json
import os
import re
import time

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://reliefweb.int"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
}

REQUEST_DELAY = 3.0

# keywords to flag down situation reports with impact data
IMPACT_REPORT_KEYWORDS = [
    "situation report",
    "sitrep",
    "flash update",
    "needs assessment",
    "humanitarian update",
    "disaster update",
    "emergency update",
]

# max number of reports to scrape the body text per event
MAX_REPORTS_PER_EVENT = 15

MAX_RETRIES = 3


def get_soup(url: str) -> BeautifulSoup:
    """fetch a url and serve up a beautifulsoup object, with some retry logic baked in."""
    print(f"    Fetching: {url}")
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=30)
            resp.raise_for_status()
            time.sleep(REQUEST_DELAY)
            return BeautifulSoup(resp.text, "lxml")
        except (requests.ConnectionError, requests.Timeout) as e:
            if attempt < MAX_RETRIES:
                wait = REQUEST_DELAY * (2 ** attempt)
                print(f"    Retry {attempt}/{MAX_RETRIES} after {wait:.0f}s: {e}")
                time.sleep(wait)
            else:
                raise


def is_impact_report(title: str, format_tag: str) -> bool:
    """check if a report looks like it might have impact/victim data inside."""
    text = f"{title} {format_tag}".lower()
    return any(kw in text for kw in IMPACT_REPORT_KEYWORDS)


def extract_numbers_from_text(text: str) -> dict:
    """extract death tolls and affected population numbers from the report text."""
    results = {
        "deaths_mentions": [],
        "affected_mentions": [],
        "displaced_mentions": [],
        "injured_mentions": [],
        "houses_mentions": [],
    }

    # Death patterns
    death_patterns = [
        r"(\d[\d,]*)\s*(?:people\s+)?(?:dead|death|killed|fatalities|lives?\s+lost|perished)",
        r"(?:death\s*toll|fatalities|deaths?)\s*(?:of|:|\s)\s*(\d[\d,]*)",
        r"(\d[\d,]*)\s+(?:lives?\s+were\s+lost|persons?\s+died)",
    ]
    for pattern in death_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        results["deaths_mentions"].extend(
            [int(m.replace(",", "")) for m in matches if m]
        )

    # Affected patterns
    affected_patterns = [
        r"(\d[\d,.]*)\s*(?:million|m)?\s*(?:people\s+)?affected",
        r"(?:affected|impacted)\s*(?:about|approximately|over|more\s+than)?\s*(\d[\d,.]*)\s*(?:million|m)?",
        r"(\d[\d,.]*)\s*(?:million|m)?\s*(?:people|persons|individuals)\s+(?:have\s+been\s+)?affected",
    ]
    for pattern in affected_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        results["affected_mentions"].extend(
            [m.replace(",", "") for m in matches if m]
        )

    # Displaced patterns
    displaced_patterns = [
        r"(\d[\d,.]*)\s*(?:million|m)?\s*(?:people\s+)?(?:displaced|evacuated|fled|homeless)",
        r"(?:displaced|evacuated)\s*(?:about|approximately|over|more\s+than)?\s*(\d[\d,.]*)\s*(?:million|m)?",
    ]
    for pattern in displaced_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        results["displaced_mentions"].extend(
            [m.replace(",", "") for m in matches if m]
        )

    # Injured patterns
    injured_patterns = [
        r"(\d[\d,]*)\s*(?:people\s+)?injured",
        r"(?:injured)\s*(?::|\s)\s*(\d[\d,]*)",
    ]
    for pattern in injured_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        results["injured_mentions"].extend(
            [int(m.replace(",", "")) for m in matches if m]
        )

    # Houses damaged/destroyed
    house_patterns = [
        r"(\d[\d,]*)\s*(?:houses?|homes?)\s*(?:damaged|destroyed|affected|submerged)",
    ]
    for pattern in house_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        results["houses_mentions"].extend(
            [int(m.replace(",", "")) for m in matches if m]
        )

    # Deduplicate
    for key in results:
        results[key] = sorted(set(results[key]), reverse=True)

    return results


def scrape_report_body(url: str) -> dict:
    """scrape the actual body text from a single reliefweb report page."""
    soup = get_soup(url)

    result = {"url": url, "body_text": "", "numbers": {}}

    # Try multiple selectors for the report body
    body_selectors = [
        ("div", {"class": "rw-report__content"}),
        ("div", {"class": "rw-article__content"}),
        ("div", {"class": "field--name-body"}),
        ("article", {}),
    ]

    for tag, attrs in body_selectors:
        body_div = soup.find(tag, attrs)
        if body_div:
            result["body_text"] = body_div.get_text(separator="\n", strip=True)
            break

    if not result["body_text"]:
        # Fallback: get all paragraph text
        paragraphs = soup.find_all("p")
        result["body_text"] = "\n".join(p.get_text(strip=True) for p in paragraphs)

    if result["body_text"]:
        result["numbers"] = extract_numbers_from_text(result["body_text"])

    return result


def load_updates_csv(filepath: str) -> list[dict]:
    """Load the updates CSV and return as list of dicts."""
    with open(filepath, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "raw")

    event_files = {
        "kerala_2018": "kerala_2018_updates.csv",
        "nigeria_2024": "nigeria_2024_updates.csv",
    }

    for event_key, csv_file in event_files.items():
        csv_path = os.path.join(data_dir, csv_file)

        if not os.path.exists(csv_path):
            print(f"WARNING: {csv_path} not found. Run reliefweb_scraper.py first.")
            continue

        print(f"\n{'='*60}")
        print(f"Processing impact reports for: {event_key}")
        print(f"{'='*60}")

        updates = load_updates_csv(csv_path)
        print(f"  Loaded {len(updates)} total updates")

        # Filter for impact-relevant reports
        impact_reports = [
            u for u in updates
            if is_impact_report(u.get("title", ""), u.get("format_tag", ""))
        ]
        print(f"  Found {len(impact_reports)} potential impact reports")

        # cap it at the max limit
        impact_reports = impact_reports[:MAX_REPORTS_PER_EVENT]
        print(f"  Scraping top {len(impact_reports)} reports for body text...")

        results = []
        for i, report in enumerate(impact_reports, 1):
            url = report.get("url", "")
            title = report.get("title", "")
            if not url:
                continue

            print(f"\n  [{i}/{len(impact_reports)}] {title[:80]}...")
            try:
                body_data = scrape_report_body(url)
                body_data["title"] = title
                body_data["date"] = report.get("date", "")
                body_data["source"] = report.get("source", "")
                results.append(body_data)
            except Exception as e:
                print(f"    ERROR: {e}")
                continue

        # save the results 
        output_path = os.path.join(data_dir, f"{event_key}_impact.json")
        with open(output_path, "w", encoding="utf-8") as f:
            # save it without throwing the massive body text into the main output
            summary = []
            for r in results:
                summary.append({
                    "title": r["title"],
                    "url": r["url"],
                    "date": r["date"],
                    "source": r["source"],
                    "numbers": r["numbers"],
                    "body_text_length": len(r["body_text"]),
                })
            json.dump(summary, f, indent=2, ensure_ascii=False)

        print(f"\n  Saved {len(results)} impact reports to {output_path}")

    print("\n" + "="*60)
    print("DONE! Impact data extraction complete.")
    print("="*60)


if __name__ == "__main__":
    main()
