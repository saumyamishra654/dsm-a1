"""
reliefweb disaster updates scraper
===================================
scrapes all the report/update entries from a reliefweb disaster page,
and handles pagination too. just uses requests + beautifulsoup

output: gives you one csv per event in data/raw/ with these columns:
  title, url, source, date, date_iso, format_tag

how to run it:
  python scrapers/reliefweb_scraper.py
"""

import csv
import os
import time
import re
from urllib.parse import urljoin, urlencode

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://reliefweb.int"

# Two events to scrape
EVENTS = {
    "kerala_2018": {
        "disaster_slug": "fl-2018-000134-ind",
        "disaster_id": "D45984",  # their internal id for it
        "label": "India: Floods and Landslides - Jun 2018",
    },
    "nigeria_2024": {
        "disaster_slug": "fl-2024-000159-nga",
        "disaster_id": "D52127",  # their internal id for it
        "label": "Nigeria: Floods - Aug 2024",
    },
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
}

# Polite delay between requests (seconds)
REQUEST_DELAY = 1.5


def get_soup(url: str) -> BeautifulSoup:
    """fetch a url and return a beautifulsoup object."""
    print(f"  Fetching: {url}")
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    time.sleep(REQUEST_DELAY)
    return BeautifulSoup(resp.text, "lxml")


def scrape_disaster_overview(slug: str) -> dict:
    """pull the disaster overview page for some metadata."""
    url = f"{BASE_URL}/disaster/{slug}"
    soup = get_soup(url)

    info = {}

    # title
    h1 = soup.find("h1")
    info["title"] = h1.get_text(strip=True) if h1 else ""

    # disaster description
    overview_section = soup.find("div", id="overview")
    if overview_section:
        desc_div = overview_section.find("div", class_="rw-disaster-page__description")
        if desc_div:
            info["description"] = desc_div.get_text(strip=True)
        else:
            paragraphs = overview_section.find_all("p")
            info["description"] = "\n".join(p.get_text(strip=True) for p in paragraphs)
    else:
        info["description"] = ""

    # glide number
    glide_dd = soup.find("dd", class_=re.compile(r"glide", re.I))
    info["glide"] = glide_dd.get_text(strip=True) if glide_dd else slug

    # affected countries
    country_tags = soup.find_all("a", href=re.compile(r"/country/"))
    info["countries"] = list({a.get_text(strip=True) for a in country_tags})

    return info


def scrape_updates_page(soup: BeautifulSoup) -> list[dict]:
    """grab all the report entries from a single updates listing page."""
    entries = []

    articles = soup.find_all("article", class_="rw-river-article")

    for article in articles:
        entry = {}

        # title and url
        title_tag = article.find("h3", class_="rw-river-article__title")
        if title_tag:
            link = title_tag.find("a")
            entry["title"] = link.get_text(strip=True) if link else title_tag.get_text(strip=True)
            entry["url"] = urljoin(BASE_URL, link["href"]) if link and link.get("href") else ""
        else:
            entry["title"] = ""
            entry["url"] = ""

        # source org(s)
        source_dd = article.find("dd", class_=re.compile(r"tag-value--source"))
        if source_dd:
            source_links = source_dd.find_all("a")
            entry["source"] = "; ".join(a.get_text(strip=True) for a in source_links)
            if not entry["source"]:
                entry["source"] = source_dd.get_text(strip=True)
        else:
            entry["source"] = ""

        # date
        date_dd = article.find("dd", class_=re.compile(r"tag-value--posted"))
        if date_dd:
            time_tag = date_dd.find("time")
            if time_tag:
                entry["date"] = time_tag.get_text(strip=True)
                entry["date_iso"] = time_tag.get("datetime", "")
            else:
                entry["date"] = date_dd.get_text(strip=True)
                entry["date_iso"] = ""
        else:
            entry["date"] = ""
            entry["date_iso"] = ""

        # format/type tag
        format_dd = article.find("dd", class_=re.compile(r"tag-value--format"))
        if format_dd:
            entry["format_tag"] = format_dd.get_text(strip=True)
        else:
            entry["format_tag"] = ""

        # country
        country_dd = article.find("dd", class_=re.compile(r"tag-value--country"))
        if country_dd:
            entry["country"] = country_dd.get_text(strip=True)
        else:
            entry["country"] = ""

        entries.append(entry)

    return entries


def get_updates_url(disaster_id: str) -> str:
    """
    put together the updates listing url using that internal reliefweb disaster id.
    (you can find these by inspecting the 'view all updates' links
    on the disaster pages).
    """
    return f"{BASE_URL}/updates?advanced-search=%28{disaster_id}%29"


def scrape_all_updates(start_url: str, max_pages: int = 50) -> list[dict]:
    """scrape all the paginated updates starting from a url."""
    all_entries = []
    current_url = start_url
    page = 0

    while current_url and page < max_pages:
        print(f"  Page {page + 1}...")
        soup = get_soup(current_url)
        entries = scrape_updates_page(soup)

        if not entries:
            print(f"  No entries found on page {page + 1}, stopping.")
            break

        all_entries.extend(entries)
        print(f"  Found {len(entries)} entries (total: {len(all_entries)})")

        # look for the next page link
        next_link = soup.find("a", rel="next")
        if not next_link:
            # Also check for pagination li with next class
            pager = soup.find("ul", class_="cd-pager")
            if pager:
                next_item = pager.find("li", class_=re.compile(r"next"))
                if next_item:
                    next_link = next_item.find("a")

        if next_link and next_link.get("href"):
            href = next_link["href"]
            # Ensure we have a full URL, not a relative one missing /updates
            if href.startswith("/"):
                current_url = BASE_URL + href
            elif href.startswith("http"):
                current_url = href
            else:
                current_url = urljoin(start_url, href)
        else:
            current_url = None

        page += 1

    return all_entries


def save_to_csv(entries: list[dict], filepath: str):
    """dump a list of dicts into a csv."""
    if not entries:
        print(f"  WARNING: No entries to save to {filepath}")
        return

    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    fieldnames = ["title", "url", "source", "date", "date_iso", "format_tag", "country"]

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(entries)

    print(f"  Saved {len(entries)} entries to {filepath}")


def save_overview(info: dict, filepath: str):
    """save disaster overview metadata to a simple text file."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        for key, value in info.items():
            f.write(f"{key}: {value}\n")
    print(f"  Saved overview to {filepath}")


def main():
    data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "raw")

    for event_key, event_config in EVENTS.items():
        slug = event_config["disaster_slug"]
        print(f"\n{'='*60}")
        print(f"Scraping: {event_config['label']}")
        print(f"Slug: {slug}")
        print(f"{'='*60}")

        # step 1: scrape the disaster info page
        print("\n[1/3] Scraping disaster overview...")
        overview = scrape_disaster_overview(slug)
        overview_path = os.path.join(data_dir, f"{event_key}_overview.txt")
        save_overview(overview, overview_path)

        # step 2: build the updates url using the disaster_id
        print("\n[2/3] Constructing updates listing URL...")
        disaster_id = event_config["disaster_id"]
        updates_url = get_updates_url(disaster_id)
        print(f"  Updates URL: {updates_url}")

        # step 3: scrape through everything with pagination
        print("\n[3/3] Scraping all updates (with pagination)...")
        entries = scrape_all_updates(updates_url)

        csv_path = os.path.join(data_dir, f"{event_key}_updates.csv")
        save_to_csv(entries, csv_path)

    print("\n" + "="*60)
    print("DONE! All events scraped successfully.")
    print("="*60)


if __name__ == "__main__":
    main()
