import requests
import time
from typing import List, Dict, Any
import pandas as pd
from datetime import datetime
from xml.etree import ElementTree as ET

HEADERS = {"User-Agent": "SaudeJa-InnovationJourney/1.0 (contact: example@example.com)"}

# ---------------------- PubMed (NCBI E-utilities) ----------------------
def search_pubmed(query: str, start_year: int, end_year: int, retmax: int = 80) -> list:
    """Return a list of PubMed IDs (PMIDs) matching the query and date window."""
    url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
    params = {
        "db": "pubmed",
        "term": query,
        "retmax": retmax,
        "retmode": "json",
        "sort": "relevance",
        "mindate": start_year,
        "maxdate": end_year,
        "datetype": "pdat"
    }
    r = requests.get(url, params=params, headers=HEADERS, timeout=30)
    r.raise_for_status()
    data = r.json()
    ids = data.get("esearchresult", {}).get("idlist", [])
    return ids

def fetch_pubmed_details(pmids: list) -> pd.DataFrame:
    """Fetch details (title, abstract, pub date) for a list of PMIDs."""
    if not pmids:
        return pd.DataFrame()
    # Use EFetch to get abstracts (XML)
    url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
    params = {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "xml"
    }
    r = requests.get(url, params=params, headers=HEADERS, timeout=60)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    rows = []
    for article in root.findall(".//PubmedArticle"):
        pmid = article.findtext(".//PMID")
        title = article.findtext(".//ArticleTitle") or ""
        abstract = " ".join([t.text or "" for t in article.findall(".//AbstractText")])
        # Date
        year = article.findtext(".//Journal/JournalIssue/PubDate/Year")
        medline_date = article.findtext(".//Journal/JournalIssue/PubDate/MedlineDate")
        if year:
            pub_date = f"{year}-01-01"
        elif medline_date:
            # Extract year from medline_date like "2019 Jan-Feb"
            pub_date = f"{medline_date[:4]}-01-01"
        else:
            pub_date = None
        rows.append({
            "pmid": pmid,
            "title": title,
            "abstract": abstract,
            "pub_date": pub_date
        })
    df = pd.DataFrame(rows)
    # Normalize date
    if not df.empty and "pub_date" in df.columns:
        df["pub_date"] = pd.to_datetime(df["pub_date"], errors="coerce").dt.date
    return df

# ---------------------- PatentsView ----------------------
def search_patentsview(query: str, start_year: int, end_year: int, per_page: int = 80) -> pd.DataFrame:
    """Query PatentsView API for patents matching query in title/abstract within year window."""
    url = "https://api.patentsview.org/patents/query"
    q = {
        "_and": [
            {"_text_any": {"patent_title": query}},
            {"_gte": {"patent_year": start_year}},
            {"_lte": {"patent_year": end_year}},
        ]
    }
    # If not many, search abstract as well by broadening query
    fields = [
        "patent_number", "patent_title", "patent_date", "patent_year",
        "assignees.assignee_organization", "inventors.inventor_last_name"
    ]
    payload = {
        "q": q,
        "f": fields,
        "o": {"per_page": per_page, "page": 1}
    }
    r = requests.post(url, json=payload, headers=HEADERS, timeout=60)
    r.raise_for_status()
    data = r.json()
    patents = data.get("patents", [])
    rows = []
    for p in patents:
        rows.append({
            "patent_number": p.get("patent_number"),
            "title": p.get("patent_title"),
            "patent_date": p.get("patent_date"),
            "assignees": ", ".join({a.get("assignee_organization","") for a in p.get("assignees", []) if a.get("assignee_organization")}),
            "inventors": ", ".join({i.get("inventor_last_name","") for i in p.get("inventors", []) if i.get("inventor_last_name")}),
        })
    df = pd.DataFrame(rows)
    if not df.empty:
        df["patent_date"] = pd.to_datetime(df["patent_date"], errors="coerce").dt.date
    return df

# ---------------------- ClinicalTrials.gov ----------------------
def search_clinical_trials(query: str, start_year: int, end_year: int, max_results: int = 80) -> pd.DataFrame:
    """Search clinical trials by text, limited by start year window (best-effort with filters)."""
    base = "https://clinicaltrials.gov/api/v2/studies"
    params = {
        "query.term": query,
        "pageSize": max_results,
    }
    r = requests.get(base, params=params, headers=HEADERS, timeout=60)
    r.raise_for_status()
    data = r.json()
    studies = data.get("studies", [])
    rows = []
    for s in studies:
        ident = s.get("protocolSection", {}).get("identificationModule", {})
        status = s.get("protocolSection", {}).get("statusModule", {})
        desc = s.get("protocolSection", {}).get("descriptionModule", {})
        nct_id = ident.get("nctId")
        title = ident.get("briefTitle")
        start = status.get("startDateStruct", {}).get("date")
        if start:
            try:
                year = int(start[:4])
            except Exception:
                year = None
        else:
            year = None
        if year is None or year < start_year or year > end_year:
            continue
        rows.append({
            "nct_id": nct_id,
            "title": title,
            "start_date": start,
            "status": status.get("overallStatus"),
            "summary": desc.get("briefSummary")
        })
    df = pd.DataFrame(rows)
    if not df.empty and "start_date" in df.columns:
        df["start_date"] = pd.to_datetime(df["start_date"], errors="coerce").dt.date
    return df
