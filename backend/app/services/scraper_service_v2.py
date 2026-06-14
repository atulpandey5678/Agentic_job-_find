"""
scraper_service_v2.py — HR Email Discovery (HTTP-only, no Playwright)

Works reliably on Windows without Playwright subprocess issues.
Uses httpx + BeautifulSoup for robust email extraction.

Strategy:
1. Resolve company website (SerpAPI company_url → Google search → slug guess)
2. Load homepage with browser-like HTTP headers
3. Extract emails from: mailto links, footer, contact elements, JSON-LD, full text
4. Find internal links to contact/careers/about pages
5. Visit up to 5 subpages and extract emails from each
6. Score and return the best HR-relevant email
"""
import re
import logging
import asyncio
import random
import httpx
from typing import Optional, Callable
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup

from app.services.contact_classifier import classify_contact, score_contact, best_contact
from app.models.schemas import StructuredContact

logger = logging.getLogger(__name__)

EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")

HR_PREFIXES_RANKED = [
    "careers", "hr", "humanresources", "talent",
    "recruit", "recruiting", "recruitment", "hiring",
    "jobs", "staffing", "people", "join", "work",
    "apply", "contact", "info", "hello", "admin",
]

JOB_BOARD_DOMAINS = {
    "linkedin.com", "indeed.com", "glassdoor.com", "naukri.com",
    "internshala.com", "google.com", "monster.com", "ziprecruiter.com",
    "foundit.in", "shine.com", "timesjobs.com", "applyboard.com",
    "instahyre.com", "cutshort.io", "wellfound.com", "angellist.com",
}

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:126.0) Gecko/20100101 Firefox/126.0",
]

NAV_KEYWORDS = {
    "contact", "careers", "career", "about", "team", "reach",
    "jobs", "hr", "hire", "enquiry", "get-in-touch",
    "write-to-us", "connect",
}

DIRECT_SUBPATHS = [
    "/contact", "/contact-us", "/contactus", "/careers",
    "/about", "/about-us", "/reach-us", "/get-in-touch",
    "/enquiry", "/connect", "/team",
]

COMPANY_TLDS = [".com", ".in", ".co.in", ".io", ".co", ".org", ".ai", ".tech"]


# ═══════════════════════════════════════════════════════════════════
# EMAIL UTILITIES
# ═══════════════════════════════════════════════════════════════════

def _is_valid_email(email: str) -> bool:
    """Filter out obviously fake / system emails."""
    email = email.lower()
    bad_suffixes = [
        ".png", ".jpg", ".gif", ".svg", ".css", ".js",
        ".pdf", ".zip", ".woff", ".webp",
    ]
    bad_phrases = [
        "example.com", "domain.com", "email.com", "test.com",
        "sentry.io", "wixpress", "placeholder", "youremail",
        "noreply", "no-reply", "donotreply", "mailer-daemon",
        "postmaster", "bounce", "unsubscribe", "wordpress",
        "developer.mozilla", "schema.org", "w3.org",
    ]
    if any(email.endswith(s) for s in bad_suffixes):
        return False
    if any(p in email for p in bad_phrases):
        return False
    parts = email.split("@")
    if len(parts) != 2:
        return False
    domain = parts[1]
    if "." not in domain or len(domain) < 4:
        return False
    # Reject if domain is a job board
    if any(jb in domain for jb in JOB_BOARD_DOMAINS):
        return False
    return True


def _prefix_score(email: str) -> int:
    """Score by email prefix — higher = more HR-relevant."""
    prefix = email.split("@")[0].lower()
    for rank, kw in enumerate(reversed(HR_PREFIXES_RANKED)):
        if prefix == kw:
            return rank + 10
        if prefix.startswith(kw) or kw in prefix:
            return rank + 1
    return 0


def _is_company_url(url: str) -> bool:
    """True if URL looks like a real company site (not a job board)."""
    if not url or not url.startswith("http"):
        return False
    return not any(d in url for d in JOB_BOARD_DOMAINS)


def get_email_confidence(email: str) -> str:
    """Public function used by contact_agent."""
    s = _prefix_score(email)
    if s >= 15:
        return "Very High"
    if s >= 8:
        return "High"
    if s >= 3:
        return "Medium"
    return "Low"


def _get_headers() -> dict:
    """Return browser-like headers with a random User-Agent."""
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Cache-Control": "max-age=0",
    }


# ═══════════════════════════════════════════════════════════════════
# EMAIL EXTRACTION FROM HTML (BeautifulSoup)
# ═══════════════════════════════════════════════════════════════════

def _extract_emails_from_page(html: str, url: str = "") -> list[dict]:
    """
    Extract emails from HTML with source scoring.
    Returns list of {"email": str, "source_score": int}
    """
    scored: list[dict] = []
    seen_emails: set = set()

    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        try:
            soup = BeautifulSoup(html, "html.parser")
        except Exception:
            return []

    def add_email(email: str, score: int):
        email = email.lower().strip().rstrip(".,;:'\"")
        if email not in seen_emails and _is_valid_email(email):
            seen_emails.add(email)
            scored.append({"email": email, "source_score": score})

    # Layer 1: mailto: links (HIGHEST confidence — intentionally published)
    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"]
        if href.startswith("mailto:"):
            email = href.replace("mailto:", "").split("?")[0].strip()
            add_email(email, 20)

    # Layer 2: <footer> tag content
    for footer in soup.find_all("footer"):
        footer_text = footer.get_text(separator=" ")
        for m in EMAIL_PATTERN.finditer(footer_text):
            add_email(m.group(), 18)
        # Also check mailto in footer specifically
        for a_tag in footer.find_all("a", href=True):
            if a_tag["href"].startswith("mailto:"):
                add_email(
                    a_tag["href"].replace("mailto:", "").split("?")[0], 22
                )

    # Layer 3: Elements with contact/footer/address in class or id
    contact_selectors = [
        lambda t: t.get("class") and any(
            "footer" in c.lower() for c in t.get("class", [])
        ),
        lambda t: t.get("class") and any(
            "contact" in c.lower() for c in t.get("class", [])
        ),
        lambda t: t.get("class") and any(
            "address" in c.lower() for c in t.get("class", [])
        ),
        lambda t: t.get("id") and "footer" in (t.get("id") or "").lower(),
        lambda t: t.get("id") and "contact" in (t.get("id") or "").lower(),
    ]
    for selector in contact_selectors:
        for el in soup.find_all(selector):
            el_text = el.get_text(separator=" ")
            for m in EMAIL_PATTERN.finditer(el_text):
                add_email(m.group(), 15)

    # Layer 4: JSON-LD structured data
    for script in soup.find_all("script", type="application/ld+json"):
        content = script.string or ""
        for m in EMAIL_PATTERN.finditer(content):
            add_email(m.group(), 16)

    # Layer 5: Full text scan (lowest priority)
    full_text = soup.get_text(separator=" ")
    for m in EMAIL_PATTERN.finditer(full_text):
        add_email(m.group(), 5)

    # Layer 6: Raw HTML scan (catches obfuscated emails)
    for m in EMAIL_PATTERN.finditer(html):
        email = m.group().lower().strip(".,;:'\"")
        add_email(email, 3)

    return scored


def _find_internal_links(html: str, base_url: str) -> list[str]:
    """Find internal links to contact/careers/about pages."""
    links: list[str] = []
    seen: set = set()
    base_domain = urlparse(base_url).netloc

    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        try:
            soup = BeautifulSoup(html, "html.parser")
        except Exception:
            return []

    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"].strip()
        text = (a_tag.get_text() or "").lower().strip()

        # Resolve relative URLs
        if href.startswith("/"):
            href = urljoin(base_url, href)
        elif not href.startswith("http"):
            continue

        # Must be same domain
        parsed = urlparse(href)
        if parsed.netloc != base_domain:
            continue

        # Check if URL path or link text matches our keywords
        path_lower = parsed.path.lower()
        text_matches = any(kw in text for kw in NAV_KEYWORDS)
        path_matches = any(kw in path_lower for kw in NAV_KEYWORDS)

        if (text_matches or path_matches) and href not in seen:
            seen.add(href)
            links.append(href)

    return links


# ═══════════════════════════════════════════════════════════════════
# HTTP FETCHING WITH RETRY
# ═══════════════════════════════════════════════════════════════════

async def _fetch_page(
    client: httpx.AsyncClient, url: str
) -> Optional[str]:
    """Fetch a page with retry on 403 (different User-Agent)."""
    for attempt in range(2):
        try:
            headers = _get_headers()
            if attempt > 0:
                # Different UA for retry
                headers["User-Agent"] = USER_AGENTS[
                    (attempt + 1) % len(USER_AGENTS)
                ]

            r = await client.get(url, headers=headers)
            if r.status_code == 200:
                return r.text
            if r.status_code == 403 and attempt == 0:
                await asyncio.sleep(0.5)
                continue  # retry with different UA
            return None
        except Exception:
            return None
    return None


# ═══════════════════════════════════════════════════════════════════
# COMPANY WEBSITE RESOLUTION
# ═══════════════════════════════════════════════════════════════════

async def _google_find_website(
    company_name: str, serpapi_key: str
) -> Optional[str]:
    """Search Google for the company website via SerpAPI."""
    query = f'"{company_name}" official website'
    params = {
        "engine": "google",
        "q": query,
        "api_key": serpapi_key,
        "num": "5",
        "hl": "en",
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(
                "https://serpapi.com/search", params=params
            )
            r.raise_for_status()
            data = r.json()

        for item in data.get("organic_results", []):
            link = item.get("link", "")
            if _is_company_url(link):
                m = re.match(r"(https?://[^/]+)", link)
                if m:
                    return m.group(1)
    except Exception:
        pass
    return None


def _slug_urls(company_name: str) -> list[str]:
    """Generate slug-based URL guesses."""
    # Clean company name
    name = company_name.lower()
    name = re.sub(r"\s*\(.*?\)", "", name)
    name = re.sub(
        r"\b(pvt|ltd|inc|llc|corp|co|private|limited|technologies|"
        r"tech|solutions|services|india|global)\b",
        "",
        name,
    )
    slug = re.sub(r"[^a-z0-9]", "", name.strip())

    if not slug or len(slug) < 2:
        return []

    urls = []
    for tld in COMPANY_TLDS:
        urls.append(f"https://www.{slug}{tld}")
        urls.append(f"https://{slug}{tld}")
    return urls


# ═══════════════════════════════════════════════════════════════════
# MAIN EMAIL DISCOVERY
# ═══════════════════════════════════════════════════════════════════

def _best_email(scored: list[dict]) -> Optional[str]:
    """Pick the best email by combined prefix + source score."""
    if not scored:
        return None
    # Deduplicate by email, keeping highest combined score
    best_per_email: dict[str, int] = {}
    for entry in scored:
        e = entry["email"]
        s = _prefix_score(e) + entry["source_score"]
        if e not in best_per_email or s > best_per_email[e]:
            best_per_email[e] = s

    if not best_per_email:
        return None

    return max(best_per_email, key=best_per_email.get)


async def scrape_company_email(
    company_name: str,
    company_url: str = "",
    log_fn: Optional[Callable[[str], None]] = None,
) -> Optional[str]:
    """
    HTTP-only email discovery (no Playwright needed).
    1. Resolve company website
    2. Fetch homepage → extract emails + find internal links
    3. Fetch up to 5 subpages → extract emails
    4. Try direct subpaths as fallback
    5. Return highest-scoring HR email
    """
    import os

    def log(msg):
        logger.debug("[EmailScraper] %s", msg)
        if log_fn:
            log_fn(msg)

    serpapi_key = os.getenv("SERPAPI_KEY", "").strip()
    all_scored: list[dict] = []

    # ── Step 1: Resolve website URL ──
    resolved_url = ""

    if _is_company_url(company_url):
        resolved_url = company_url.rstrip("/")
        log(f"  Using company_url: {resolved_url}")
    elif serpapi_key:
        log(f"  Searching Google for: {company_name}")
        found = await _google_find_website(company_name, serpapi_key)
        if found:
            resolved_url = found
            log(f"  Found: {resolved_url}")

    if not resolved_url:
        # Try slug-based guesses
        guesses = _slug_urls(company_name)
        if guesses:
            resolved_url = guesses[0]
            log(f"  Guessing: {resolved_url}")
        else:
            log(f"  No URL for {company_name}")
            return None

    # ── Step 2: Fetch homepage and extract ──
    async with httpx.AsyncClient(
        timeout=10.0, follow_redirects=True
    ) as client:
        log(f"  Fetching homepage: {resolved_url}")
        homepage_html = await _fetch_page(client, resolved_url)

        if homepage_html:
            # Extract emails from homepage
            homepage_emails = _extract_emails_from_page(
                homepage_html, resolved_url
            )
            all_scored.extend(homepage_emails)

            # Check if we already have a strong HR email
            best = _best_email(all_scored)
            if best and _prefix_score(best) >= 8:
                log(f"  Found on homepage: {best}")
                return best

            # ── Step 3: Find and visit internal links ──
            internal_links = _find_internal_links(
                homepage_html, resolved_url
            )
            log(f"  Found {len(internal_links)} internal links")

            # Also add direct subpath guesses
            for subpath in DIRECT_SUBPATHS:
                full_url = resolved_url + subpath
                if full_url not in internal_links:
                    internal_links.append(full_url)

            # Visit up to 8 subpages
            visited = 0
            for link_url in internal_links[:8]:
                await asyncio.sleep(0.3)  # polite delay
                page_html = await _fetch_page(client, link_url)
                if page_html:
                    visited += 1
                    page_emails = _extract_emails_from_page(
                        page_html, link_url
                    )
                    all_scored.extend(page_emails)

                    # Early exit if strong email found
                    best = _best_email(all_scored)
                    if best and _prefix_score(best) >= 8:
                        log(f"  Found on subpage: {best}")
                        return best

            log(f"  Visited {visited} subpages")

        else:
            # Homepage failed — try slug alternatives and direct subpaths
            log("  Homepage failed, trying alternatives")
            slug_urls = _slug_urls(company_name)
            alternatives = slug_urls[:4] + [
                resolved_url + sp for sp in DIRECT_SUBPATHS[:5]
            ]

            for alt_url in alternatives:
                await asyncio.sleep(0.3)
                alt_html = await _fetch_page(client, alt_url)
                if alt_html:
                    alt_emails = _extract_emails_from_page(
                        alt_html, alt_url
                    )
                    all_scored.extend(alt_emails)

                    best = _best_email(all_scored)
                    if best and _prefix_score(best) >= 8:
                        log(f"  Found on alt: {best}")
                        return best

    # ── Step 4: Return best email found ──
    best = _best_email(all_scored)
    if best:
        log(f"  Best found: {best} ({get_email_confidence(best)})")
    else:
        log(f"  No email found for {company_name}")

    return best


# ═══════════════════════════════════════════════════════════════════
# STRUCTURED CONTACT DISCOVERY (Module 4)
# ═══════════════════════════════════════════════════════════════════

def _extract_page_title(html: str) -> str:
    """Extract the <title> from HTML."""
    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        try:
            soup = BeautifulSoup(html, "html.parser")
        except Exception:
            return ""
    title_tag = soup.find("title")
    return title_tag.get_text().strip() if title_tag else ""


async def discover_contacts(
    company_name: str,
    company_url: str = "",
    is_small_startup: bool = False,
    log_fn: Optional[Callable[[str], None]] = None,
) -> list[StructuredContact]:
    """
    Enhanced contact discovery: returns ALL discovered emails as classified,
    scored StructuredContact objects (not just the best one).

    Crawls homepage + internal contact/careers/about pages, extracts emails
    from each, classifies by type, and scores them.
    """
    import os

    def log(msg):
        logger.debug("[discover_contacts] %s", msg)
        if log_fn:
            log_fn(msg)

    serpapi_key = os.getenv("SERPAPI_KEY", "").strip()
    resolved_url = ""

    # Resolve website (reuse existing logic)
    if _is_company_url(company_url):
        resolved_url = company_url.rstrip("/")
    elif serpapi_key:
        found = await _google_find_website(company_name, serpapi_key)
        if found:
            resolved_url = found

    if not resolved_url:
        guesses = _slug_urls(company_name)
        if guesses:
            resolved_url = guesses[0]
        else:
            return []

    # Collect (email -> StructuredContact) keeping highest score per email
    found_contacts: dict[str, StructuredContact] = {}

    def add_contacts_from_html(html: str, page_url: str):
        page_title = _extract_page_title(html)
        scored_emails = _extract_emails_from_page(html, page_url)
        for entry in scored_emails:
            email = entry["email"]
            ctype = classify_contact(email, page_url, page_title, is_small_startup)
            cscore = score_contact(ctype)
            existing = found_contacts.get(email)
            if existing is None or cscore > existing.contact_score:
                found_contacts[email] = StructuredContact(
                    email=email,
                    source_url=page_url,
                    page_title=page_title,
                    contact_type=ctype,
                    contact_score=cscore,
                )

    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
        log(f"  discover_contacts scanning {resolved_url}")
        homepage_html = await _fetch_page(client, resolved_url)
        if homepage_html:
            add_contacts_from_html(homepage_html, resolved_url)

            # Find and visit internal contact/careers pages
            internal_links = _find_internal_links(homepage_html, resolved_url)
            for subpath in DIRECT_SUBPATHS:
                full_url = resolved_url + subpath
                if full_url not in internal_links:
                    internal_links.append(full_url)

            for link_url in internal_links[:8]:
                await asyncio.sleep(0.3)
                page_html = await _fetch_page(client, link_url)
                if page_html:
                    add_contacts_from_html(page_html, link_url)
                    # Early exit if we have a high-quality contact
                    if any(c.contact_score >= 90 for c in found_contacts.values()):
                        break
        else:
            # Homepage failed — try slug alternatives
            for alt_url in _slug_urls(company_name)[:4]:
                await asyncio.sleep(0.3)
                alt_html = await _fetch_page(client, alt_url)
                if alt_html:
                    add_contacts_from_html(alt_html, alt_url)

    contacts = list(found_contacts.values())
    log(f"  discover_contacts found {len(contacts)} contacts for {company_name}")
    return contacts
