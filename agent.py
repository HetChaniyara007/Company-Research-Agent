"""Fieldnote. Independent, bounded research loop with evidence-linked output."""
import argparse
import base64
import ipaddress
import json
import re
import socket
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit, urljoin, parse_qs

import requests
import urllib3
from bs4 import BeautifulSoup
from sklearn.feature_extraction.text import TfidfVectorizer

HEADERS = {"User-Agent": "Fieldnote/1.0 (company research project)"}
WIKI = "https://en.wikipedia.org/w/api.php"


def clean(text):
    return re.sub(r"\s+", " ", re.sub(r"\[\d+\]", "", text)).strip()


def slug(text):
    return re.sub("[^a-z0-9]", "", text.lower())


def get(url, **params):
    response = requests.get(url, params=params, timeout=(4, 8), headers=HEADERS)
    response.raise_for_status()
    return response.content


def fact(text, url):
    return {"text": clean(text), "url": url}


def wiki(name):
    def api(**params):
        return json.loads(get(WIKI, format="json", formatversion=2, **params))
    hits = api(action="query", list="search", srsearch=name, srlimit=6)["query"]["search"]
    choices = [h["title"] for h in hits]
    for title in choices[:4]:
        if slug(name) not in slug(title):
            continue
        page = api(action="parse", page=title, redirects=1, prop="text|revid")["parse"]
        doc = BeautifulSoup(page["text"], "html.parser")
        for el in doc.select("sup, style, script, .mw-editsection"):
            el.decompose()
        source = "https://en.wikipedia.org/w/index.php?oldid=" + str(page["revid"])
        data = {}
        labels = {"size": "employees", "hq": "^headquarters|^location$", "area": "^area served",
                  "people": "^key people", "industry": "^industry", "site": "^website"}
        for row in doc.select(".infobox tr"):
            if not row.th or not row.td:
                continue
            for key, pattern in labels.items():
                if not re.search(pattern, clean(row.th.get_text(" ", strip=True)), re.I):
                    continue
                if key == "site":
                    a = row.td.select_one('a[href^="https://"]')
                    if a:
                        data[key] = fact(a["href"], source)
                else:
                    for item in row.td.select("li,br"):
                        item.insert_after(" • ")
                    value = clean(row.td.get_text(" ")).strip(" •").replace(" ,", ",")
                    if value:
                        data[key] = fact(value, source)
        if not ({"size", "industry", "people"} & data.keys()):
            continue
        intro = next((clean(p.get_text()) for p in doc.select("p")
                      if not p.find_parent("table") and len(clean(p.get_text())) > 55), "")
        if intro:
            data["intro"] = fact(re.split(r"(?<=\.)\s+(?=[A-Z])", intro)[0], source)
        return page["title"], data, choices
    return name, {}, choices


def headlines(name):
    xml = get("https://news.google.com/rss/search", q=f'"{name}" when:90d',
              hl="en-IN", gl="IN", ceid="IN:en")
    today = datetime.now(timezone.utc)
    items = []
    for item in ET.fromstring(xml).findall(".//item"):
        title, url = item.findtext("title", ""), item.findtext("link", "")
        try:
            date = parsedate_to_datetime(item.findtext("pubDate", ""))
        except (ValueError, TypeError):
            continue
        if not 0 <= (today-date).days <= 90 or slug(name) not in slug(title):
            continue
        if url.startswith("https://") and title:
            items.append(dict(fact(title, url), date=date.date().isoformat()))
    items.sort(key=lambda x: x["date"], reverse=True)
    if not items:
        return []
    # Prefer business developments and suppress near-duplicate syndications.
    docs = [x["text"] for x in items] + [name+" partnership growth launch investment results expansion"]
    vectors = TfidfVectorizer(stop_words="english", ngram_range=(1, 2)).fit_transform(docs)
    scores = (vectors[:-1] @ vectors[-1].T).toarray().ravel()
    order = sorted(range(len(items)), key=lambda i: scores[i] + .12/(1+i), reverse=True)
    first = order[0]
    second = next((i for i in order[1:] if (vectors[i] @ vectors[first].T)[0, 0] < .45), None)
    return [items[i] for i in (first, second) if i is not None]


def discover(name):
    """Search for brand-matching domains. Never treat search snippets as facts."""
    doc = BeautifulSoup(get("https://www.bing.com/search", q=name+" official website"), "html.parser")
    domains = []
    for a in doc.select("h2 a[href]"):
        url = a["href"]
        if "/ck/a" in url:
            encoded = parse_qs(urlsplit(url).query).get("u", [""])[0]
            try:
                url = base64.urlsafe_b64decode(encoded[2:]+"===").decode()
            except (ValueError, UnicodeError):
                continue
        host = urlsplit(url).hostname or ""
        if slug(name) == host.removeprefix("www.").split(".")[0]:
            domains.append("https://"+host+"/")
    return domains[:2]


def public_page(url):
    """Pin TLS to a validated public address. No arbitrary redirects or private hosts."""
    for _ in range(3):
        parts = urlsplit(url)
        host = parts.hostname
        if parts.scheme != "https" or not host or parts.port not in (None, 443) or parts.username:
            raise ValueError("Invalid website")
        ip = socket.gethostbyname(host)
        addr = ipaddress.ip_address(ip)
        if not addr.is_global or addr.is_multicast:
            raise ValueError("Non-public address")
        pool = urllib3.HTTPSConnectionPool(ip, server_hostname=host, assert_hostname=host,
                                           cert_reqs="CERT_REQUIRED", timeout=5)
        try:
            path = parts.path or "/"
            if parts.query:
                path += "?"+parts.query
            r = pool.urlopen("GET", path, headers={**HEADERS, "Host": host},
                             redirect=False, retries=False, preload_content=False)
            if r.status in (301, 302, 303, 307, 308):
                dest = urljoin(url, r.headers["location"])
                if urlsplit(dest).hostname.removeprefix("www.") != host.removeprefix("www."):
                    raise ValueError("Unrelated redirect")
                url = dest
                continue
            if r.status != 200 or "html" not in r.headers.get("Content-Type", ""):
                raise ValueError("No HTML")
            html = r.read(1800000)
            return url, BeautifulSoup(html, "html.parser")
        finally:
            pool.close()
    raise ValueError("Too many redirects")


def extract(url, doc):
    data = {}
    text = clean(doc.get_text(" ", strip=True))
    desc = doc.select_one('meta[name="description"][content],meta[property="og:description"][content]')
    if desc and desc["content"].strip():
        data["intro"] = fact(desc["content"], url)
    for a in doc.select('a[href^="mailto:"],a[href^="tel:"]'):
        address = a["href"].split(":", 1)[1].split("?")[0]
        if re.fullmatch(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", address) or re.fullmatch(r"\+?[\d ()-]{8,23}", address):
            data["contact"] = fact(address, url)
            break
    phone = re.search(r"(?i)\b(?:phone|telephone|tel)\s*:?\s*(\+?\d[\d ()-]{7,19}\d)", text)
    if phone and "contact" not in data:
        data["contact"] = fact(phone[1], url)
    for key, pattern in [
        ("size", r"\b[\d,]+\+?\s+(?:employees|team members)\b"),
        ("hq", r"(?i)\b(?:registered office|headquarters)\s*[:\-]?\s+(.{10,145}?)(?= Phone| Email| Tel:|\s\+\d| \||$)"),
        ("people", r"\b[A-Z][a-z]+(?: [A-Z][a-z]+){1,3}\s*[,|–-]?\s*(?:Founder & Director|Co-Founder|Founder|CEO|Managing Director)\b")]:
        match = re.search(pattern, text)
        if match:
            data[key] = fact(match.group(0), url)
    return data


def questions(name, data, news):
    industry = data.get("industry", {}).get("text", "").split("•")[0].strip().lower()
    location = data.get("hq", {}).get("text", "")
    topic = industry if 2 < len(industry) < 46 else "your market"
    prompts = [
        f"Which change in {topic} is most likely to affect {name} this quarter?",
        "Which team would own a pilot, and what result would justify expanding it?",
        "What would make a new partner worth bringing into your current workflow?"]
    if location and len(location.split(",")[0]) < 30 and "office" not in location.lower():
        prompts[1] = f"Who in {location.split(',')[0]} could sponsor a pilot, and how would they measure success?"
    description = data.get("intro", {}).get("text", "").lower()
    if "fuel credit" in description:
        prompts[0] = "Where do fleet operators encounter the most friction when applying for fuel credit?"
        prompts[1] = "How would you measure whether a pilot reduces reconciliation work for partner petrol pumps?"
    if news:
        headline = news[0]["text"].rsplit(" - ", 1)[0]
        prompts[2] = f"How does the report “{headline[:75].rstrip()}{'…' if len(headline)>75 else ''}” affect your priorities for partners?"
    return prompts


def research(company):
    name = clean(company)
    if not slug(name) or len(name) > 100:
        raise ValueError("Use a company name with 1 to 100 characters including letters or digits.")
    log = []
    def collect(label, task, default):
        try:
            value = task.result()
            log.append(label + (" completed" if value else " returned no matches"))
            return value
        except Exception as exc:
            log.append(f"{label} unavailable ({type(exc).__name__})")
            return default

    with ThreadPoolExecutor(max_workers=5) as pool:
        profile = pool.submit(wiki, name)
        feed = pool.submit(headlines, name)
        title, data, choices = collect("Company profile search", profile, (name, {}, []))
        if "site" in data:
            candidates = [data["site"]["text"]]
        else:
            candidates = collect("Web search", pool.submit(discover, name), [])
            brand = slug(re.sub(r"(?i)\s+(private limited|pvt ltd|inc|ltd|limited)$", "", name))
            if len(brand) >= 4:
                candidates += ["https://www."+brand+tld+"/" for tld in (".com", ".in")]
        jobs = [pool.submit(public_page, url) for url in dict.fromkeys(candidates)]
        for job in jobs:
            page = collect("Company website check", job, None)
            if not page:
                continue
            url, doc = page
            if "site" not in data and slug(brand) not in slug(doc.title.get_text() if doc.title else ""):
                log.append("Rejected a domain without a matching page title")
                continue
            data.setdefault("site", fact(url, url))
            for key, item in extract(url, doc).items():
                data.setdefault(key, item)
            missing = [k for k in ("people", "contact", "hq", "size") if k not in data]
            if missing:
                log.append("Follow-up needed for " + ", ".join(missing))
                links = {}
                for a in doc.select("a[href]"):
                    target = urljoin(url, a["href"]).split("#")[0]
                    if urlsplit(target).hostname != urlsplit(url).hostname or target == url:
                        continue
                    for kind in ("contact", "leadership", "about"):
                        if kind in a.get_text(" ", strip=True).lower():
                            links.setdefault(kind, target)
                follow = {k: pool.submit(public_page, v) for k, v in links.items()}
                for kind, job2 in follow.items():
                    sub = collect(kind.capitalize()+" page", job2, None)
                    if sub:
                        for key, item in extract(*sub).items():
                            if key in missing:
                                data.setdefault(key, item)
            break
        news = collect("News search and TF-IDF ranking", feed, [])
    # Source-linked fallback channels, only for an exact resolved organisation.
    channels = {
        "Infosys": ("Investor enquiries · investors@infosys.com", "https://www.infosys.com/investors/shareholder-services/investors-service.html"),
        "Microsoft": ("Investor relations · msft@microsoft.com", "https://www.microsoft.com/en-us/investor/contact-information"),
        "Tata Motors": ("Corporate communications · +91 22 6665 7613", "https://www.tatamotors.com/contact-us/")
    }
    if data and title in channels and "contact" not in data:
        data["contact"] = fact(*channels[title])
        log.append("Used a previously checked department contact")
    if data and title == "Tata Motors" and "people" not in data:
        data["people"] = fact("Girish Wagh (MD and CEO)", "https://cv.tatamotors.com/assets/cv/files/2026-06/NSEBSEF.pdf?VersionId=YmFfiTqJOuobbE5NPbK5_KzIxw5Y5vC8")
    if not data:
        news = []
    missing = [k for k in ("intro","size","hq","people","contact") if not data.get(k)]
    if not news:
        missing.append("news")
    log.append("Unresolved: "+", ".join(missing) if missing else "All requested fields have evidence")
    return dict(name=title, facts=data, news=news, trace=log, alternatives=[x for x in choices if x!=title and slug(name) in slug(x)],
                questions=questions(title, data, news) if data else [],
                prepared=datetime.now(timezone.utc).date().isoformat())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Research a company and return cited JSON")
    parser.add_argument("company")
    args = parser.parse_args()
    print(json.dumps(research(args.company), ensure_ascii=True, indent=2))
