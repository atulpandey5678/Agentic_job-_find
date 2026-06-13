"""
scraper_service.py — Google Jobs scraper + HR Email Discovery

=== Job Scraping ===
Strategy 1: SerpAPI Google Jobs (preferred, set SERPAPI_KEY in .env)
Strategy 2: Playwright direct Google Jobs (fallback, may hit CAPTCHA)

=== HR Email Discovery ===
For each company, we try in order:
  Step 1: Use company_url from SerpAPI if it's a direct company site
  Step 2: Search Google for "<company> official site contact email" via SerpAPI
  Step 3: Try slug-based URL guesses (www.{slug}.com, www.{slug}.in, etc.)
  Step 4: Fast httpx scan of candidate URLs + subpaths
  Step 5: Playwright deep scan for JS-rendered pages (checks mailto: links + text)
  Step 6: Score and return the most HR-relevant email found
"""
import re
import json
import logging
import asyncio
import httpx
from typing import Optional, Callable
from playwright.async_api import async_playwright

logger = logging.getLogger(__name__)

EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")

# Ordered highest → lowest HR relevance
HR_KEYWORDS_RANKED = [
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

COMPANY_TLDS = [".com", ".in", ".co.in", ".io", ".co", ".org"]

CONTACT_SUBPATHS = [
    "", "/contact", "/contact-us", "/contactus",
    "/careers", "/about", "/about-us", "/team",
    "/hr", "/jobs", "/work-with-us", "/join-us",
]


# ═══════════════════════════════════════════════════════════════════
# EMAIL UTILITIES
# ═══════════════════════════════════════════════════════════════════

def _score_email(email: str) -> int:
    """Higher = more likely to be an HR/contact email."""
    prefix = email.split("@")[0].lower()
    for rank, kw in enumerate(reversed(HR_KEYWORDS_RANKED)):
        if prefix == kw:
            return rank + 10   # exact match gets big bonus
        if prefix.startswith(kw) or kw in prefix:
            return rank + 1
    return 0


def _is_valid_email(email: str) -> bool:
    """Filter out obviously fake / system emails."""
    email = email.lower()
    bad_suffixes = [".png", ".jpg", ".gif", ".svg", ".css", ".js", ".pdf", ".zip", ".woff"]
    bad_phrases = [
        "example.com", "domain.com", "email.com", "test.com",
        "sentry.io", "wixpress", "placeholder", "youremail",
        "noreply", "no-reply", "donotreply", "mailer-daemon",
        "postmaster", "bounce", "unsubscribe",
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
    return True


def _extract_emails(text: str) -> list[str]:
    found = set()
    for m in EMAIL_PATTERN.finditer(text):
        email = m.group().lower().strip(".,;:\"'<>")
        if _is_valid_email(email):
            found.add(email)
    return list(found)


def _best_email(emails: list[str]) -> Optional[str]:
    if not emails:
        return None
    return max(emails, key=_score_email)


def get_email_confidence(email: str) -> str:
    s = _score_email(email)
    if s >= 15: return "Very High"
    if s >= 8:  return "High"
    if s >= 3:  return "Medium"
    return "Low"


# ═══════════════════════════════════════════════════════════════════
# JOB SCRAPING — SerpAPI
# ═══════════════════════════════════════════════════════════════════

async def _scrape_via_serpapi(query: str, serpapi_key: str, log_fn=None) -> list[dict]:
    def log(msg):
        if log_fn: log_fn(msg)

    log(f"SerpAPI: searching — {query}")
    params = {
        "engine": "google_jobs",
        "q": query,
        "api_key": serpapi_key,
        "hl": "en",
        "gl": "in",
        "ltype": "1",
        "num": "20",
    }
    try:
        async with httpx.AsyncClient(timeout=25.0) as client:
            r = await client.get("https://serpapi.com/search", params=params)
            r.raise_for_status()
            data = r.json()

        raw = data.get("jobs_results", [])
        if not raw:
            log("SerpAPI: 0 results")
            return []

        jobs = []
        for item in raw:
            title = item.get("title", "")
            company = item.get("company_name", "")
            if not title or not company:
                continue
            url = ""
            for opt in item.get("apply_options", []):
                url = opt.get("link", "")
                if url:
                    break
            jobs.append({
                "company_name": company,
                "job_title": title,
                "location": item.get("location", ""),
                "job_url": url or f"https://www.google.com/search?q={company.replace(' ','+')}+careers",
                "job_description": (item.get("description") or "")[:4000],
                "source": "Google Jobs",
                "company_url": item.get("company_link", ""),
            })

        log(f"SerpAPI: found {len(jobs)} listings")
        return jobs

    except httpx.HTTPStatusError as e:
        codes = {401: "Invalid API key", 429: "Rate limit reached"}
        log(f"SerpAPI error: {codes.get(e.response.status_code, e.response.status_code)}")
        return []
    except Exception as e:
        log(f"SerpAPI error: {str(e)[:80]}")
        return []


# ═══════════════════════════════════════════════════════════════════
# JOB SCRAPING — Playwright fallback
# ═══════════════════════════════════════════════════════════════════

async def _scrape_via_playwright(query: str, log_fn=None) -> list[dict]:
    def log(msg):
        if log_fn: log_fn(msg)

    encoded = query.replace(" ", "+")
    url = f"https://www.google.com/search?q={encoded}+jobs&ibp=htl%3Bjobs&hl=en&udm=8"
    jobs = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
        )
        ctx = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1366, "height": 768},
            locale="en-US",
        )
        page = await ctx.new_page()
        await page.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")

        try:
            log(f"Playwright: opening Google Jobs for '{query}'")
            await page.goto(url, timeout=30000, wait_until="networkidle")
            await asyncio.sleep(3)

            body = await page.evaluate("() => document.body.innerText.slice(0,300)")
            if any(w in body.lower() for w in ["unusual traffic", "captcha", "robot"]):
                log("CAPTCHA detected — add SERPAPI_KEY for reliable access")
                return []

            try:
                await page.click('button:has-text("Accept all")', timeout=3000)
                await asyncio.sleep(1)
            except Exception:
                pass

            cards = await page.evaluate("""
                () => {
                    const out = [], seen = new Set();
                    for (const sel of ['li.iFjolb','.MKkpGc li','[jsname="MKkpGc"] li','.KLsYvd']) {
                        const items = [...document.querySelectorAll(sel)];
                        if (!items.length) continue;
                        items.slice(0,15).forEach(c => {
                            const t = c.querySelector('.BjJfJf,[class*="title"],h3')?.innerText?.trim()||'';
                            const co = c.querySelector('.vNEEBe,[class*="company"]')?.innerText?.trim()||'';
                            const lo = c.querySelector('.Qk80Jf,[class*="location"]')?.innerText?.trim()||'';
                            const k = t+'|'+co;
                            if (t && co && !seen.has(k)) { seen.add(k); out.push({t,co,lo}); }
                        });
                        break;
                    }
                    return out;
                }
            """)
            log(f"Playwright: found {len(cards)} job cards")
            for c in cards:
                jobs.append({
                    "company_name": c["co"], "job_title": c["t"], "location": c.get("lo",""),
                    "job_url": f"https://www.google.com/search?q={c['co'].replace(' ','+')}+{c['t'].replace(' ','+')}+jobs",
                    "job_description": f"{c['t']} position at {c['co']}",
                    "source": "Google Jobs", "company_url": "",
                })
        except Exception as e:
            log(f"Playwright error: {str(e)[:100]}")
        finally:
            await browser.close()

    return jobs


# ═══════════════════════════════════════════════════════════════════
# MAIN JOB SEARCH ENTRY POINT
# ═══════════════════════════════════════════════════════════════════

async def scrape_job_listings(query: str, log_fn=None) -> list[dict]:
    import os
    def log(msg):
        logger.info("[Scraper] %s", msg)
        if log_fn: log_fn(msg)

    key = os.getenv("SERPAPI_KEY", "").strip()
    if key:
        log("Using SerpAPI")
        jobs = await _scrape_via_serpapi(query, key, log_fn=log)
        if jobs:
            return jobs
        log("SerpAPI returned 0 — trying Playwright")

    log("Trying Playwright direct scrape")
    return await _scrape_via_playwright(query, log_fn=log)


# ═══════════════════════════════════════════════════════════════════
# COMPANY WEBSITE RESOLUTION
# ═══════════════════════════════════════════════════════════════════

def _is_company_url(url: str) -> bool:
    """True if URL looks like a real company site (not a job board)."""
    if not url or not url.startswith("http"):
        return False
    return not any(d in url for d in JOB_BOARD_DOMAINS)


def _slug(company_name: str) -> str:
    """'Acme Corp (India)' → 'acmecorp'"""
    name = company_name.lower()
    name = re.sub(r"\s*\(.*?\)", "", name)          # strip parenthetical
    name = re.sub(r"\b(pvt|ltd|inc|llc|corp|co|private|limited|technologies|tech|solutions|services|india)\b", "", name)
    return re.sub(r"[^a-z0-9]", "", name.strip())


async def _google_find_company_website(company_name: str, serpapi_key: str) -> Optional[str]:
    """
    Use SerpAPI Google Search to find the official company website.
    Query: '<company> official site HR contact email careers'
    """
    query = f"{company_name} official website careers contact"
    params = {
        "engine": "google",
        "q": query,
        "api_key": serpapi_key,
        "num": "5",
        "hl": "en",
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get("https://serpapi.com/search", params=params)
            r.raise_for_status()
            data = r.json()

        results = data.get("organic_results", [])
        for item in results:
            link = item.get("link", "")
            if _is_company_url(link):
                # Extract base domain
                m = re.match(r"(https?://[^/]+)", link)
                if m:
                    return m.group(1)
    except Exception:
        pass
    return None


def _build_candidate_urls(company_name: str, company_url: str) -> list[str]:
    """Build list of URLs to try, ordered best → worst."""
    candidates: list[str] = []

    # 1. Direct URL from SerpAPI job listing
    if _is_company_url(company_url):
        base = company_url.rstrip("/")
        for sub in CONTACT_SUBPATHS:
            candidates.append(base + sub)
        return candidates  # if we have a real URL, only use that

    # 2. Slug-based guesses
    sl = _slug(company_name)
    if sl and len(sl) >= 2:
        for tld in COMPANY_TLDS:
            base = f"https://www.{sl}{tld}"
            for sub in CONTACT_SUBPATHS[:6]:  # first 6 subpaths
                candidates.append(base + sub)

    return candidates


# ═══════════════════════════════════════════════════════════════════
# EMAIL SCRAPING — HTTP (fast)
# ═══════════════════════════════════════════════════════════════════

async def _http_scan(urls: list[str]) -> list[str]:
    all_emails: list[str] = []
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,*/*",
        "Accept-Language": "en-US,en;q=0.9",
    }
    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True, headers=headers) as client:
        for url in urls:
            try:
                r = await client.get(url)
                if r.status_code == 200:
                    emails = _extract_emails(r.text)
                    all_emails.extend(emails)
                    # Stop if we already have a strong HR email
                    if any(_score_email(e) >= 8 for e in all_emails):
                        break
            except Exception:
                pass
    return all_emails


# ═══════════════════════════════════════════════════════════════════
# EMAIL SCRAPING — Playwright (deep, for JS sites)
# ═══════════════════════════════════════════════════════════════════

async def _playwright_scan(urls: list[str], log_fn=None) -> list[str]:
    def log(msg):
        if log_fn: log_fn(msg)

    all_emails: list[str] = []
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage",
                      "--disable-blink-features=AutomationControlled"],
            )
            ctx = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
                viewport={"width": 1280, "height": 720},
            )
            page = await ctx.new_page()
            # Block images/fonts to speed up
            await page.route(
                "**/*.{png,jpg,jpeg,gif,svg,woff,woff2,ttf,eot,ico,mp4,webm,css}",
                lambda r: r.abort(),
            )

            for url in urls[:6]:
                try:
                    await page.goto(url, timeout=14000, wait_until="domcontentloaded")
                    await asyncio.sleep(0.8)

                    # 1. Grab visible text
                    text = await page.evaluate("() => document.body.innerText || ''")
                    all_emails.extend(_extract_emails(text))

                    # 2. Grab mailto: hrefs — most reliable source
                    mailto = await page.evaluate("""
                        () => [...document.querySelectorAll('a[href^="mailto:"]')]
                              .map(a => a.href.replace('mailto:','').split('?')[0].toLowerCase().trim())
                              .filter(e => e.includes('@'))
                    """)
                    all_emails.extend([e for e in mailto if _is_valid_email(e)])

                    # 3. Also scan raw HTML for obfuscated patterns
                    html = await page.content()
                    all_emails.extend(_extract_emails(html))

                    if any(_score_email(e) >= 8 for e in all_emails):
                        break

                except Exception as ex:
                    log(f"  Playwright page error ({url[:40]}…): {str(ex)[:60]}")

            await browser.close()
    except Exception as e:
        log(f"  Playwright scan failed: {str(e)[:80]}")

    return all_emails


# ═══════════════════════════════════════════════════════════════════
# MAIN EMAIL DISCOVERY ENTRY POINT
# ═══════════════════════════════════════════════════════════════════

async def scrape_company_email(
    company_name: str,
    company_url: str = "",
    log_fn: Optional[Callable[[str], None]] = None,
) -> Optional[str]:
    """
    Delegates to the improved v2 email discovery engine.
    v2 focuses on: Google search → real website → footer/contact page targeting.
    """
    from app.services.scraper_service_v2 import scrape_company_email as _v2_scrape
    return await _v2_scrape(
        company_name=company_name,
        company_url=company_url,
        log_fn=log_fn,
    )
