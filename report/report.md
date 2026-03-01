# Disaster Evolution & Response Pipeline
## Assignment 1 — Data Scraping & EDA

**Course:** Data Systems & Methods (DSM)  
**Student:** Saumya Mishra  
**Events:** Kerala Floods 2018 (Historical) vs Nigeria Floods 2024 (Recent)  
**Data Source:** ReliefWeb — HTML scraping only, no API  

---

## 1. Event Selection

### Criteria
For this assignment, we were asked to select a recent and old event to compare. **GDACS** (the originally suggested source) had to be rejected — there were issues with regards to the website being unavilable/unresponsive.**EM-DAT** was also evaluated but rejected due to mandatory account registration before any data is visible. **ReliefWeb** was selected as the sole data source: it is publicly accessible, server-side rendered, has predictable URL structures, and maintains rich paginated update listings for each disaster with consistent HTML selectors.

Both the events I chose were floods.

### Event A — Kerala Floods, India (August 2018)
- **GLIDE:** FL-2018-000134-IND | **ReliefWeb ID:** D45984
- **Page title:** "India: Floods and Landslides — Jun 2018" (covers the full 2018 monsoon disaster season from June)
- The August 2018 peak event was the worst flooding in Kerala since 1924. Heavy monsoon rains breached 35 of 54 major reservoirs.
- **Deaths:** 483 | **Affected:** 5.4 million | **Displaced (peak):** 1.4 million | **Damage:** ~USD 3 billion
- **Source:** Kerala Post Disaster Needs Assessment (PDNA), World Bank / Govt. of India, October 2018

### Event B — Nigeria Floods (August 2024)
- **GLIDE:** FL-2024-000159-NGA | **ReliefWeb ID:** D52127
- Multi-state flooding across 34 Nigerian states. A dam breach in Alau, Borno State in September 2024 was a major secondary event displacing ~390,000 people from Maiduguri city overnight.
- **Deaths:** 320 | **Affected:** 1.3 million | **Displaced:** 390,000 | **Damage:** ~USD 500 million (est.)
- **Source:** OCHA Nigeria Situation Reports, IFRC DREF Operations, NEMA reports

### Justification for Pair
Both are flood disasters in tropical/subtropical regions but differ in geographic context (South Asia vs West Africa), institutional capacity (India's mature emergency apparatus vs Nigeria's UN-dependent response), and scale (5.4M vs 1.3M affected). This contrast makes the comparative analysis interesting, because there are multiple potential axes to consider differences along.

---

## 2. Data Collection Methodology

### 2.1 Scraping Architecture

I used the requests library for HTTP and BeautifulSoup (lxml parser) for HTML parsing.

**Scraper 1 — scrapers/reliefweb_scraper.py**

The scraper visits each disaster's ReliefWeb page, finds the updates listing URL using the internal ReliefWeb disaster ID (obtained by inspecting the "View all updates" link in the browser), then paginates through all result pages.

Key CSS selectors identified by browser inspection:
| Field | Selector |
|---|---|
| Report title | `h3.rw-river-article__title > a` |
| Source org | `dd[class*="tag-value--source"] a` |
| Date (ISO) | `dd[class*="tag-value--posted"] time[datetime]` |
| Format tag | `dd[class*="tag-value--format"]` |
| Next page | `a[rel="next"]` or `li[class*="next"] a` |

A politeness delay of **1.5 seconds** between requests was enforced throughout. The pagination loop continued until no "next" link was found, ensuring exhaustive collection. The last page for each event had a partial entry count (6 for Kerala, 16 for Nigeria), confirming the scraper reached the true end of each listing.

**Scraper 2 — scrapers/report_scraper.py**

A secondary scraper visited the body pages of up to 15 impact-relevant reports per event (filtered by keywords: "situation report", "sitrep", "flash update", "needs assessment"). It extracted free text and applied regex patterns to pull victim figures, displaced counts, and damage estimates. A retry mechanism with exponential backoff (3 attempts, delay × 2^n) handled transient DNS failures encountered mid-run.

### 2.2 Failures and Mitigations

| Failure | Cause | Resolution |
|---|---|---|
| GDACS rejected | JS-rendered pages, login required | Switched to ReliefWeb |
| EM-DAT rejected | Mandatory registration wall | Switched to ReliefWeb |
| Valencia 2024 rejected | No dedicated ReliefWeb disaster page | Switched to Nigeria Floods 2024 |
| DNS failure mid-scrape (Nigeria report scraper) | ReliefWeb rate-limiting / transient network error | Added retry with exponential backoff; re-ran successfully |
| Disaster ID mismatch (initial run) | Extracted wrong ID from slug (e.g. "2018" instead of "45984") | Corrected by inspecting the "View all updates" href in browser |
| Empty `country` field in CSV | ReliefWeb tags not present on all cards | Field noted as incomplete; not used in analysis |
| Description field empty in overview | Dynamic content loaded separately | Accepted; overview text pulled from report bodies instead |

### 2.3 Data Collected

| | Kerala 2018 | Nigeria 2024 |
|---|---|---|
| Total reports scraped | 346 | 396 |
| Date range | Jun 2018 — Aug 2022 | Aug 2024 — Dec 2025 |
| Unique source orgs | 76 | 68 |
| Impact reports body-scraped | 15 | 15 |
| Total rows in enriched CSV | 346 | 396 |

---

## 3. Temporal Analysis

### 3.1 Response Delta

The response delta is used to measure the lag between event onset and first document on ReliefWeb.

**Kerala:** The disaster page covers *"India: Floods and Landslides — Jun 2018"* — a broader monsoon season classification. The earliest document (6 Jun 2018) is an ECHO landslide bulletin unrelated to the August flooding. Filtering to flood-specific documents post-onset (August 8, 2018), the first Kerala-specific humanitarian alert appeared on **9 Aug 2018** — 1 day after onset — an ACT Alliance emergency alert, followed by an ECHO Kerala Floods bulletin on 10 Aug. The Government of India had already been filing multi-state monsoon situation reports from August 1.

**Effective response delta: ≈1 day.**

**Nigeria:** The ReliefWeb page (D52127) was created and populated from the ground up for this event. The first document appeared on **13 Aug 2024**, an OCHA regional bulletin: *"Humanitarians sound the alarm on impact of flooding across West and Central Africa."* This is 12 days after the August 1 onset.

**Effective response delta: 12 days.**

| Event | Onset | First Report | Delta |
|---|---|---|---|
| Kerala 2018 | 8 Aug 2018 | 9 Aug 2018 | **~1 day** |
| Nigeria 2024 | 1 Aug 2024 | 13 Aug 2024 | **12 days** |

The 12× difference in response would appear to reflect the strength of India's emergency institutions (IMD, NDMA, KSDMA) versus Nigeria's reliance on UN/NGO coordination pipelines to reach the international documentation stage.

### 3.2 Report Volume Over Time

The dual-timeline plot below shows the cumulative report count from event onset for each disaster. You can see Kerala's coverage peak sharply in the first 60 days, after which it plateaus, which is consistent with an acute-phase emergency. Nigeria's ramp is slower to start but sustains a longer accumulation arc, reflecting a protracted multi-season humanitarian operation.

![Dual-Timeline Report Volume](dual_timeline.png)
*Figure 1. Cumulative report volume for both events, measured in days from event onset. Kerala peaks sharply within the first 60 days (acute emergency phase) then plateaus. Nigeria ramps more slowly but sustains accumulation over 16+ months (protracted humanitarian operation).*

### 3.3 Sentiment Analysis

TextBlob polarity scores (−1 = very negative, +1 = very positive) were applied to all 742 scraped report titles.

| Metric | Kerala 2018 | Nigeria 2024 |
|---|---|---|
| Mean polarity | **−0.053** | **−0.005** |
| NEUTRAL titles | 65.3% (226) | 78.3% (310) |
| NEGATIVE titles | 27.2% (94) | 11.6% (46) |
| POSITIVE titles | 7.5% (26) | 10.1% (40) |

![Sentiment Stability Over Time](sentiment_stability.png)
*Figure 2. Weekly average sentiment polarity in report titles, from event onset (weeks 0–26). Both events begin negative or neutral and drift toward neutral over time. Kerala shows a sharper early negative spike (weeks 1–3), Nigeria shows a flatter, more sustained profile.*

![Sentiment Distribution](sentiment_distribution.png)
*Figure 3. Sentiment label breakdown for both events. Kerala has nearly 3× the proportion of negative-sentiment titles compared to Nigeria.*

Kerala's higher negative score is driven by early acute-phase Situation Reports using language like "catastrophic", "rescue operations", "breach", "casualties". Nigeria's titles are more bureaucratic and UN-procedural ("brief", "update #3", "flash report #172"), pulling the mean toward neutral.

---

## 4. Entity & Source Analysis

Source organizations were classified into 7 categories using keyword-based string matching (no ML required at this scale). Rules matched on org name substrings (e.g. "ocha", "unicef", "wfp" → UN Agency; "oxfam", "irc", "save the children" → NGO; "govt", "ministry", "ndma" → Government).

![Source Distribution](source_distribution.png)
*Figure 4. Source category breakdown for each event. The contrast between Kerala (Government-dominant) and Nigeria (UN Agency-dominant) is striking.*

| Category | Kerala | Kerala% | Nigeria | Nigeria% |
|---|---|---|---|---|
| Government | 171 | 49.4% | 1 | 0.3% |
| UN Agency | 12 | 3.5% | 251 | 63.4% |
| NGO | 27 | 7.8% | 35 | 8.8% |
| Red Cross/IFRC | 9 | 2.6% | 16 | 4.0% |
| Regional/IO | 25 | 7.2% | 11 | 2.8% |
| Other* | 102 | 29.5% | 82 | 20.7% |

*\*Kerala's "Other" (102) comprises: unclassified orgs (98), International Media (3), Research/Academic (1) — merged into one category for simplicity.*

**Key insight:** Kerala's response is almost entirely self-documented — nearly half of all reports come from Indian government sources (IMD, NDMA, Kerala SDMA, Ministry of Home Affairs). Nigeria's coverage is almost entirely UN-driven: OCHA, UNICEF, WFP, WHO, IOM, FAO, and UNHCR jointly account for 63% of all reports. This is a direct proxy for institutional self-sufficiency.

Format breakdown also differs meaningfully:

| Format | Kerala | Nigeria |
|---|---|---|
| News & Press Release | 183 (52.9%) | 101 (25.5%) |
| Situation Report | 94 (27.2%) | 126 (31.8%) |
| Infographic | 3 (0.9%) | 61 (15.4%) |
| Analysis | 10 (2.9%) | 37 (9.3%) |
| Assessment | 4 (1.2%) | 36 (9.1%) |

Nigeria's heavier proportion of Infographics (15%) and Assessments (9%) reflects a structured UN humanitarian operation with dedicated comms outputs. Kerala's dominance of News & Press Releases reflects a more media-reactive, government-press release driven documentation style.

---

## 5. Comparative Insights

### 5.1 Forgotten Crisis Index (FCI)

The Forgotten Crisis Index measures international media and humanitarian attention relative to the humanitarian scale of the disaster:

**FCI = Total Reports ÷ (Total Affected Population ÷ 1,000)**

A higher FCI means more coverage per person affected. A lower FCI signals under-representation relative to scale.

| Event | Reports | Affected | FCI | Verdict |
|---|---|---|---|---|
| Kerala 2018 | 346 | 5,400,000 | **0.064** | Under-reported |
| Nigeria 2024 | 396 | 1,300,000 | **0.305** | Over-covered |

![Forgotten Crisis Index](forgotten_crisis_index.png)
*Figure 5. FCI comparison across three panels: index value, raw report count, and people affected. Despite Kerala affecting 4× more people, Nigeria generated approximately 4.8× more reports per 1,000 affected.*

Kerala 2018 affected 5.4 million people but generated only 346 reports — a FCI of 0.064. Nigeria 2024 affected 1.3 million people and generated 396 reports — FCI of 0.305. The ratio is approximately 4.8:1 in Nigeria's favour.

This is the core "Forgotten Crisis" finding: **India's self-sufficiency makes Kerala invisible to international humanitarian systems.** Because India did not require large-scale international appeals, OCHA, IFRC, and major INGOs generated far fewer reports than they would for an equivalently scaled event in a less institutionally capable country.

### 5.2 Vulnerability Benchmark (INFORM Risk Index, 2024)

INFORM (Index for Risk Management) is a publicly available composite risk index maintained by the European Commission's Joint Research Centre. It provides country-level scores for Hazard & Exposure, Vulnerability, and Lack of Coping Capacity.

| Dimension | India (for Kerala) | Nigeria |
|---|---|---|
| Hazard & Exposure | **7.4** | 6.8 |
| Vulnerability | 4.9 | **7.1** |
| Lack of Coping Capacity | **4.2** | **7.6** |
| Overall Risk | 5.6 | **7.2** |

![Vulnerability Benchmark Radar](vulnerability_benchmark.png)
*Figure 6. INFORM Risk Index radar chart (2024 edition, HDX). Nigeria (orange) scores substantially higher on Vulnerability and Lack of Coping Capacity. India scores higher on Hazard & Exposure.*

Both countries face comparably high physical hazard exposure (7.4 vs 6.8). The divergence comes from structural factors: Nigeria scores 7.1 on Vulnerability (vs India's 4.9) and 7.6 on Lack of Coping Capacity (vs India's 4.2). This means that for similar physical hazard intensity, Nigeria's population suffers disproportionately more — reflecting weaker access to healthcare, social safety nets, early warning, and post-disaster recovery mechanisms.

### 5.3 Impact Comparison

![Impact Comparison](impact_comparison.png)
*Figure 7. Side-by-side comparison of deaths, displaced population (in thousands), and estimated economic damage. Kerala dominates on all three raw metrics but received less international attention.*

| Metric | Kerala 2018 | Nigeria 2024 |
|---|---|---|
| Deaths | 483 | 320 |
| Displaced (K) | 1,400 | 390 |
| Economic damage (USD M) | ~3,000 | ~500 |

Kerala's absolute impact was substantially larger on every metric — 51% more deaths, 3.6× more displaced, 6× more economic damage. Yet it received a FCI 4.8× lower than Nigeria.

---

## 6. Interactive Dashboard

An interactive Streamlit dashboard (`dashboard/app.py`) was built to explore the data visually. It includes:

- **Dual-Timeline** — cumulative report volume for both events relative to event onset, filterable by source category
- **Resilience Radar** — five-axis spider chart comparing Hazard, Vulnerability, Coping Capacity, Media Coverage (FCI normalised), and Fatality Severity
- **Sentiment Stability** — weekly average polarity trend across first 26 weeks post-onset
- **Source Category Donut Charts** — per-event breakdown by org type
- **FCI Bar Chart** with inline interpretation

**To run locally:**
```bash
cd "Desktop/Ashoka/sem 8/dsm/assignment1"
source venv/bin/activate
streamlit run dashboard/app.py
```

---

## 7. Conclusions

**Finding 1 — Response speed reflects institutional capacity.**
Kerala's flood-specific documentation began within 1 day of onset; Nigeria's took 12 days. India's domestic agencies (IMD, NDMA, KSDMA) were publishing situation reports before international organisations had filed a single document. Nigeria's response depended entirely on UN coordination infrastructure, which operates more slowly.

**Finding 2 — Humanitarian scale does not predict international attention.**
Kerala affected 5.4 million people — 4× Nigeria's scale — but received proportionally 4.8× less international coverage per person (FCI 0.064 vs 0.305). India's self-sufficiency shields it from the international humanitarian gaze. This is the structural mechanism behind the "Forgotten Crisis" — not deliberate neglect, but the absence of an international aid operation that would generate documentation.

**Finding 3 — Vulnerability explains why Nigeria attracted more resources despite smaller scale.**
Nigeria's INFORM scores reveal a structurally more fragile state: 7.1/10 on Vulnerability and 7.6/10 on Lack of Coping Capacity vs India's 4.9 and 4.2. This gap justifies the outsized UN/NGO mobilisation for a smaller event — the per-capita humanitarian impact in Nigeria is simply higher because the support systems to absorb disaster are weaker.

**Finding 4 — Sentiment encodes operational phase.**
Kerala's news titles carry stronger negative polarity (mean −0.053) concentrated in the first 3–4 weeks of acute crisis. Nigeria's near-neutral mean (−0.005) reflects a prolonged bureaucratic operation: OCHA situation reports, cluster bulletins, and flash reports dominated by factual language rather than crisis urgency. Sentiment trajectory is a proxy for the operational phase of a disaster response.

**Finding 5 — Format distribution signals response type.**
Kerala's 53% News & Press Release dominance reflects a government-press release communication style. Nigeria's heavy Situaton Report (32%) + Infographic (15%) + Assessment (9%) mix is the signature of a structured OCHA-led humanitarian operation with dedicated information management outputs.

---

## 8. Limitations

- **INFORM scores are country-level** and do not reflect Kerala-specific or Borno-specific subnational risk, which may differ significantly from national averages.
- **Sentiment analysis used TextBlob** (lexicon-based), which performs poorly on humanitarian jargon and multilingual titles (several Nigeria reports are in French). A fine-tuned transformer model would improve accuracy.
- **Impact figures** (deaths, displaced, damage) were sourced from OCHA/IFRC reports cited in the scraped data and the PDNA. They represent final/best-available figures and may differ from preliminary counts.
- **The FCI** is a simple ratio and does not account for event duration (Nigeria's operation spans 16+ months vs Kerala's 4 months), which inflates Nigeria's report count.
- **Source classification** uses keyword matching and has a large "Other" bucket (29.5% Kerala, 20.7% Nigeria). A richer taxonomy and ML classifier would improve coverage.
- **No cross-event date normalisation** was applied to sentiment stability — the two events run on different calendar timelines and direct week-by-week comparison should be interpreted cautiously.

---

*Data source: ReliefWeb (reliefweb.int) | INFORM Risk Index (JRC, European Commission, 2024 edition)*
*All scraping performed with `requests` + `BeautifulSoup`. No proprietary APIs used.*