"""
scraper_service_v2.py — Improved HR Email Discovery (v2.1 — High Hit Rate)

Strategy (optimized for Indian company websites):
1. Google search for the company's actual website (not URL guessing)
2. Load the website homepage with extended wait + scroll to bottom (lazy-load trigger)
3. Expanded footer detection: <footer>, last 25% of page, class/id patterns, JSON-LD
4. Find contact/careers links using expanded Indian-specific nav keywords
5. Navigate to up to 5 contact/careers pages found in navigation
6. Full-page raw HTML regex scan as fallback
7. Score emails by WHERE they were found (footer > contact page > body text)
8. Fallback: slug-based URL guessing + subpath scanning (Indian patterns)

Key improvements over v2.0:
- Scroll to bottom before extraction (triggers lazy-loaded footers)
- Expanded footer selectors (bottom, foot, contact-info, address, site-info)
- Indian-specific nav keywords (reach us, enquiry, write to us, etc.)
- More subpaths (/reach-us, /get-in-touch, /enquiry, /about/contact, etc.)
- Full page HTML regex scan as fallback (mailto, JSON-LD, comments, data attrs)
- Visit up to 5 nav links instead of 3
- Better error recovery (timeout on one page doesn't stop the scan)
"""
import re
import logging
import asyncio
import httpx
from typing import Optional, Callable
from urllib.parse import urljoin, urlparse
from playwright.async_api import async_playwright

logger = logging.getLogger(__name__)

EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")

# Ordered highest → lowest HR relevance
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

# Navigation link keywords that lead to contact/careers pages (expanded for Indian sites)
NAV_KEYWORDS = [
    "contact", "careers", "about", "team", "jobs", "hire",
    "work with us", "join us", "get in touch", "reach us",
    "write to us", "enquiry", "inquiry", "connect",
    "connect with us", "reach out", "talk to us",
]

# Href patterns to match navigation links (even if link text doesn't match keywords)
NAV_HREF_PATTERNS = [
    "/contact", "/reach", "/enquiry", "/inquiry", "/about",
    "/careers", "/connect", "/get-in-touch", "/reach-us",
    "/write-to-us", "/join", "/jobs", "/hire",
]

# Extended subpaths for Indian company patterns
FALLBACK_SUBPATHS = [
    "/contact",
    "/contact-us",
    "/contactus",
    "/careers",
    "/about",
    "/about-us",
    "/aboutus",
    "/reach-us",
    "/get-in-touch",
    "/enquiry",
    "/inquiry",
    "/write-to-us",
    "/connect-with-us",
    "/connect",
    "/about/contact",
    "/about-us/contact",
    "/company/contact",
    "/footer",
    "/team",
    "/jobs",
]


# ═══════════════════════════════════════════════════════════════════
# EMAIL UTILITIES
# ═══════════════════════════════════════════════════════════════════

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
    """Extract valid emails from text."""
    found = set()
    for m in EMAIL_PATTERN.finditer(text):
        email = m.group().lower().strip(".,;:\"'<>")
        if _is_valid_email(email):
            found.add(email)
    return list(found)


def _extract_emails_from_html(html: str) -> list[str]:
    """
    Full HTML regex scan — extracts emails from:
    - Standard text patterns
    - mailto: links
    - JSON-LD structured data
    - HTML comments
    - data-* attributes
    """
    found = set()

    # Standard email pattern across all HTML
    for m in EMAIL_PATTERN.finditer(html):
        email = m.group().lower().strip(".,;:\"'<>")
        if _is_valid_email(email):
            found.add(email)

    # Explicit mailto: links (highest confidence in raw HTML)
    mailto_matches = re.findall(
        r'mailto:([a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})',
        html, re.IGNORECASE
    )
    for email in mailto_matches:
        email = email.lower().split("?")[0].strip()
        if _is_valid_email(email):
            found.add(email)

    # JSON-LD structured data (Schema.org contactPoint)
    jsonld_blocks = re.findall(
        r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html, re.DOTALL | re.IGNORECASE
    )
    for block in jsonld_blocks:
        for m in EMAIL_PATTERN.finditer(block):
            email = m.group().lower().strip(".,;:\"'<>")
            if _is_valid_email(email):
                found.add(email)

    # HTML comments
    comments = re.findall(r'<!--(.*?)-->', html, re.DOTALL)
    for comment in comments:
        for m in EMAIL_PATTERN.finditer(comment):
            email = m.group().lower().strip(".,;:\"'<>")
            if _is_valid_email(email):
                found.add(email)

    # data-* attributes
    data_attrs = re.findall(r'data-[a-z\-]+="([^"]*)"', html, re.IGNORECASE)
    for attr_val in data_attrs:
        for m in EMAIL_PATTERN.finditer(attr_val):
            email = m.group().lower().strip(".,;:\"'<>")
            if _is_valid_email(email):
                found.add(email)

    return list(found)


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


# ═══════════════════════════════════════════════════════════════════
# STEP 1: FIND COMPANY WEBSITE VIA GOOGLE SEARCH
# ═══════════════════════════════════════════════════════════════════

async def _google_find_company_website(company_name: str, serpapi_key: str) -> Optional[str]:
    """
    Search Google for the company's official website.
    Returns the base URL (e.g., https://www.acme.com) or None.
    """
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
            r = await client.get("https://serpapi.com/search", params=params)
            r.raise_for_status()
            data = r.json()

        results = data.get("organic_results", [])
        for item in results:
            link = item.get("link", "")
            if _is_company_url(link):
                m = re.match(r"(https?://[^/]+)", link)
                if m:
                    return m.group(1)
    except Exception as e:
        logger.debug("Google website search failed for %s: %s", company_name, str(e)[:60])
    return None


# ═══════════════════════════════════════════════════════════════════
# STEP 2: SMART PAGE DISCOVERY (footer + nav links + full HTML scan)
# ═══════════════════════════════════════════════════════════════════

async def _scroll_to_bottom(page):
    """Scroll to the bottom of the page to trigger lazy-loaded content."""
    try:
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await asyncio.sleep(1.5)
    except Exception:
        pass


async def _discover_emails_smart(base_url: str, company_name: str, log_fn=None) -> list[dict]:
    """
    Load the company homepage with Playwright, then:
    1. Wait 3s after load + scroll to bottom (lazy-load trigger)
    2. Extract emails from expanded footer detection
    3. Find contact/careers links using expanded nav keywords + href patterns
    4. Visit up to 5 pages and extract emails
    5. Full-page raw HTML scan as fallback on each page
    
    Returns list of {"email": str, "source_score": int} 
    where source_score reflects WHERE the email was found.
    """
    def log(msg):
        if log_fn:
            log_fn(msg)

    scored_emails: list[dict] = []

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
            # Block heavy resources to speed up
            await page.route(
                "**/*.{png,jpg,jpeg,gif,svg,woff,woff2,ttf,eot,ico,mp4,webm}",
                lambda r: r.abort(),
            )

            # ── Load homepage ──
            try:
                await page.goto(base_url, timeout=20000, wait_until="domcontentloaded")
                # Wait 3 seconds for dynamic content to render
                await asyncio.sleep(3)
                # Scroll to bottom to trigger lazy-loaded footers
                await _scroll_to_bottom(page)
            except Exception as e:
                log(f"  Could not load {base_url}: {str(e)[:50]}")
                # Don't give up entirely — try to continue if page partially loaded
                try:
                    current_url = page.url
                    if not current_url or current_url == "about:blank":
                        await browser.close()
                        return []
                except Exception:
                    await browser.close()
                    return []

            # ── Extract from expanded footer on homepage ──
            footer_emails = await _extract_footer_emails_expanded(page)
            for email in footer_emails:
                scored_emails.append({"email": email, "source_score": 20})

            # If we already have a strong HR email from footer, we're done
            if any(_prefix_score(e["email"]) >= 8 for e in scored_emails):
                log(f"  Found HR email in homepage footer")
                await browser.close()
                return scored_emails

            # ── Extract mailto: links from entire page ──
            mailto_emails = await _extract_mailto_links(page)
            for email in mailto_emails:
                if email not in [e["email"] for e in scored_emails]:
                    scored_emails.append({"email": email, "source_score": 15})

            # ── Full page HTML scan (fallback for homepage) ──
            html_emails = await _full_page_html_scan(page)
            for email in html_emails:
                if email not in [e["email"] for e in scored_emails]:
                    scored_emails.append({"email": email, "source_score": 10})

            # ── Extract JSON-LD / Schema.org emails ──
            jsonld_emails = await _extract_jsonld_emails(page)
            for email in jsonld_emails:
                if email not in [e["email"] for e in scored_emails]:
                    scored_emails.append({"email": email, "source_score": 16})

            # Check if we already have a good email before navigating further
            if any(_prefix_score(e["email"]) >= 8 for e in scored_emails):
                log(f"  Found HR email on homepage")
                await browser.close()
                return scored_emails

            # ── Find contact/careers links in nav and footer (expanded) ──
            contact_links = await _find_nav_links_expanded(page, base_url)
            log(f"  Found {len(contact_links)} contact/careers links")

            # ── Visit up to 5 contact/careers pages ──
            visited_count = 0
            for link_url in contact_links[:5]:
                try:
                    await page.goto(link_url, timeout=15000, wait_until="domcontentloaded")
                    # Wait for content + scroll to bottom
                    await asyncio.sleep(2)
                    await _scroll_to_bottom(page)
                    visited_count += 1

                    # Expanded footer emails on this page
                    page_footer_emails = await _extract_footer_emails_expanded(page)
                    for email in page_footer_emails:
                        if email not in [e["email"] for e in scored_emails]:
                            scored_emails.append({"email": email, "source_score": 18})

                    # Mailto links on this page
                    page_mailto = await _extract_mailto_links(page)
                    for email in page_mailto:
                        if email not in [e["email"] for e in scored_emails]:
                            scored_emails.append({"email": email, "source_score": 15})

                    # JSON-LD on subpage
                    page_jsonld = await _extract_jsonld_emails(page)
                    for email in page_jsonld:
                        if email not in [e["email"] for e in scored_emails]:
                            scored_emails.append({"email": email, "source_score": 16})

                    # Body text on contact page (lower priority)
                    body_text = await page.evaluate("() => document.body?.innerText || ''")
                    body_emails = _extract_emails(body_text)
                    for email in body_emails:
                        if email not in [e["email"] for e in scored_emails]:
                            scored_emails.append({"email": email, "source_score": 8})

                    # Full HTML scan on this page as well
                    page_html_emails = await _full_page_html_scan(page)
                    for email in page_html_emails:
                        if email not in [e["email"] for e in scored_emails]:
                            scored_emails.append({"email": email, "source_score": 10})

                    # Early exit if we found a strong HR email
                    if any(_prefix_score(e["email"]) >= 8 for e in scored_emails):
                        break

                except Exception as e:
                    # Better error recovery: log but continue to next page
                    log(f"  Page load failed ({link_url[:40]}...): {str(e)[:30]}, trying next...")
                    continue

            log(f"  Visited {visited_count} subpages")
            await browser.close()

    except Exception as e:
        log(f"  Playwright smart scan failed: {str(e)[:80]}")

    return scored_emails


async def _extract_footer_emails_expanded(page) -> list[str]:
    """
    Expanded footer detection:
    - <footer> tag
    - Elements with class/id containing: bottom, foot, contact-info, address, site-info
    - Last 25% of page body (by DOM position)
    - Elements within last 500px of page height
    - role="contentinfo" elements
    """
    emails = []
    try:
        footer_data = await page.evaluate("""
            () => {
                const results = { text: '', mailto: [] };
                const seen = new Set();
                
                function addEmailsFromElement(el) {
                    if (!el) return;
                    results.text += ' ' + (el.innerText || '');
                    const links = el.querySelectorAll('a[href^="mailto:"]');
                    links.forEach(a => {
                        const email = a.href.replace('mailto:', '').split('?')[0].toLowerCase().trim();
                        if (email.includes('@') && !seen.has(email)) {
                            seen.add(email);
                            results.mailto.push(email);
                        }
                    });
                }
                
                // 1. <footer> tag
                const footer = document.querySelector('footer');
                addEmailsFromElement(footer);
                
                // 2. Elements with footer-like class/id
                const selectors = [
                    '[class*="footer"]', '[id*="footer"]',
                    '[class*="bottom"]', '[id*="bottom"]',
                    '[class*="foot"]', '[id*="foot"]',
                    '[class*="contact-info"]', '[id*="contact-info"]',
                    '[class*="contactinfo"]', '[id*="contactinfo"]',
                    '[class*="address"]', '[id*="address"]',
                    '[class*="site-info"]', '[id*="site-info"]',
                    '[class*="siteinfo"]', '[id*="siteinfo"]',
                    '[role="contentinfo"]',
                ];
                
                for (const sel of selectors) {
                    try {
                        const els = document.querySelectorAll(sel);
                        els.forEach(el => {
                            if (el !== footer) addEmailsFromElement(el);
                        });
                    } catch(e) {}
                }
                
                // 3. Last 25% of page body children (by DOM position)
                try {
                    const body = document.body;
                    if (body) {
                        const children = Array.from(body.children);
                        const startIdx = Math.floor(children.length * 0.75);
                        for (let i = startIdx; i < children.length; i++) {
                            addEmailsFromElement(children[i]);
                        }
                    }
                } catch(e) {}
                
                // 4. Elements within last 500px of page height
                try {
                    const pageHeight = document.body.scrollHeight;
                    const threshold = pageHeight - 500;
                    if (threshold > 0) {
                        const allElements = document.querySelectorAll('div, section, aside, p, span, a');
                        for (const el of allElements) {
                            const rect = el.getBoundingClientRect();
                            const absTop = rect.top + window.scrollY;
                            if (absTop >= threshold) {
                                // Only grab text from small elements to avoid re-scanning whole page
                                if (el.children.length < 10) {
                                    const text = el.innerText || '';
                                    if (text.includes('@') && text.length < 500) {
                                        results.text += ' ' + text;
                                    }
                                    // Check for mailto in these bottom elements
                                    if (el.tagName === 'A' && el.href && el.href.startsWith('mailto:')) {
                                        const email = el.href.replace('mailto:', '').split('?')[0].toLowerCase().trim();
                                        if (email.includes('@') && !seen.has(email)) {
                                            seen.add(email);
                                            results.mailto.push(email);
                                        }
                                    }
                                }
                            }
                        }
                    }
                } catch(e) {}
                
                return results;
            }
        """)

        # Mailto links from footer (highest priority)
        for email in footer_data.get("mailto", []):
            if _is_valid_email(email) and email not in emails:
                emails.append(email)

        # Text-based extraction from footer
        text_emails = _extract_emails(footer_data.get("text", ""))
        for email in text_emails:
            if email not in emails:
                emails.append(email)

    except Exception:
        pass

    return emails


async def _extract_mailto_links(page) -> list[str]:
    """Extract all mailto: links from the page."""
    emails = []
    try:
        mailto = await page.evaluate("""
            () => [...document.querySelectorAll('a[href^="mailto:"]')]
                  .map(a => a.href.replace('mailto:', '').split('?')[0].toLowerCase().trim())
                  .filter(e => e.includes('@'))
        """)
        for email in mailto:
            if _is_valid_email(email) and email not in emails:
                emails.append(email)
    except Exception:
        pass
    return emails


async def _extract_jsonld_emails(page) -> list[str]:
    """Extract emails from JSON-LD / Schema.org structured data."""
    emails = []
    try:
        jsonld_content = await page.evaluate("""
            () => {
                const scripts = document.querySelectorAll('script[type="application/ld+json"]');
                let content = '';
                scripts.forEach(s => { content += ' ' + (s.textContent || ''); });
                return content;
            }
        """)
        if jsonld_content:
            for m in EMAIL_PATTERN.finditer(jsonld_content):
                email = m.group().lower().strip(".,;:\"'<>")
                if _is_valid_email(email) and email not in emails:
                    emails.append(email)
    except Exception:
        pass
    return emails


async def _full_page_html_scan(page) -> list[str]:
    """
    Get the full raw HTML of the page and scan with regex.
    Catches emails that are hidden in comments, data attributes,
    JSON-LD, or obfuscated in the DOM.
    """
    emails = []
    try:
        html = await page.content()
        if html:
            found = _extract_emails_from_html(html)
            for email in found:
                if email not in emails:
                    emails.append(email)
    except Exception:
        pass
    return emails


async def _find_nav_links_expanded(page, base_url: str) -> list[str]:
    """
    Find contact/careers page links using:
    - Link text matching expanded keywords
    - Href patterns matching common contact paths
    - Links with mail/phone icons (common in Indian sites)
    """
    links = []
    try:
        found = await page.evaluate("""
            (config) => {
                const { keywords, hrefPatterns } = config;
                const results = [];
                const seen = new Set();
                
                const allAnchors = document.querySelectorAll('a[href]');
                for (const a of allAnchors) {
                    const text = (a.innerText || a.textContent || '').toLowerCase().trim();
                    const href = a.href || '';
                    const hrefLower = href.toLowerCase();
                    
                    if (!href.startsWith('http')) continue;
                    if (seen.has(href)) continue;
                    
                    let matched = false;
                    
                    // Check if link text matches our keywords
                    if (keywords.some(kw => text.includes(kw))) {
                        matched = true;
                    }
                    
                    // Check if href path matches our patterns
                    if (!matched) {
                        try {
                            const urlPath = new URL(href).pathname.toLowerCase();
                            if (hrefPatterns.some(p => urlPath.includes(p))) {
                                matched = true;
                            }
                        } catch(e) {}
                    }
                    
                    // Check for mail/phone icons near the link (Indian site pattern)
                    if (!matched) {
                        const hasIcon = a.querySelector('i, svg, img');
                        if (hasIcon) {
                            const iconClasses = (hasIcon.className || '').toLowerCase();
                            const iconSrc = (hasIcon.getAttribute('src') || '').toLowerCase();
                            if (iconClasses.includes('mail') || iconClasses.includes('envelope') ||
                                iconClasses.includes('email') || iconClasses.includes('phone') ||
                                iconSrc.includes('mail') || iconSrc.includes('email')) {
                                matched = true;
                            }
                        }
                    }
                    
                    if (matched) {
                        seen.add(href);
                        results.push(href);
                    }
                }
                return results;
            }
        """, {"keywords": NAV_KEYWORDS, "hrefPatterns": NAV_HREF_PATTERNS})

        # Filter to same-domain links only
        base_domain = urlparse(base_url).netloc
        for url in found:
            parsed = urlparse(url)
            if parsed.netloc == base_domain or parsed.netloc.endswith("." + base_domain):
                if url not in links:
                    links.append(url)

    except Exception:
        pass

    return links


# ═══════════════════════════════════════════════════════════════════
# STEP 3: FAST HTTP FALLBACK (for when Playwright isn't needed)
# ═══════════════════════════════════════════════════════════════════

async def _http_quick_scan(urls: list[str]) -> list[dict]:
    """Quick HTTP scan of URLs, extracting emails with basic scoring."""
    scored: list[dict] = []
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,*/*",
    }
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers=headers) as client:
        for url in urls[:10]:
            try:
                r = await client.get(url)
                if r.status_code != 200:
                    continue
                html = r.text

                # Full HTML regex scan (catches mailto, JSON-LD, comments, data attrs)
                all_emails = _extract_emails_from_html(html)

                # Check for mailto: in HTML (strong signal)
                mailto_matches = re.findall(
                    r'mailto:([a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})',
                    html, re.IGNORECASE
                )
                for email in mailto_matches:
                    email = email.lower().split("?")[0].strip()
                    if _is_valid_email(email) and not any(e["email"] == email for e in scored):
                        scored.append({"email": email, "source_score": 12})

                # Check footer section specifically
                footer_match = re.search(r'<footer[^>]*>(.*?)</footer>', html, re.DOTALL | re.IGNORECASE)
                if footer_match:
                    footer_emails = _extract_emails(footer_match.group(1))
                    for email in footer_emails:
                        if not any(e["email"] == email for e in scored):
                            scored.append({"email": email, "source_score": 15})

                # Elements with footer-like classes in raw HTML
                footer_class_matches = re.findall(
                    r'<[^>]*(?:class|id)="[^"]*(?:footer|bottom|contact-info|address|site-info)[^"]*"[^>]*>(.*?)</(?:div|section|aside|footer)>',
                    html, re.DOTALL | re.IGNORECASE
                )
                for match in footer_class_matches:
                    match_emails = _extract_emails(match)
                    for email in match_emails:
                        if not any(e["email"] == email for e in scored):
                            scored.append({"email": email, "source_score": 13})

                # JSON-LD structured data
                jsonld_blocks = re.findall(
                    r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
                    html, re.DOTALL | re.IGNORECASE
                )
                for block in jsonld_blocks:
                    block_emails = _extract_emails(block)
                    for email in block_emails:
                        if not any(e["email"] == email for e in scored):
                            scored.append({"email": email, "source_score": 14})

                # All remaining emails from full scan (lowest priority)
                for email in all_emails:
                    if not any(e["email"] == email for e in scored):
                        scored.append({"email": email, "source_score": 3})

                # Early exit if strong email found
                if any(_prefix_score(e["email"]) >= 8 for e in scored):
                    break

            except Exception:
                # Better error recovery: continue to next URL on failure
                continue

    return scored


# ═══════════════════════════════════════════════════════════════════
# MAIN EMAIL DISCOVERY ENTRY POINT (v2.1)
# ═══════════════════════════════════════════════════════════════════

def _best_email_scored(scored_emails: list[dict]) -> Optional[str]:
    """Pick the best email using combined prefix score + source score."""
    if not scored_emails:
        return None

    # Combined score = prefix relevance + where it was found
    def combined_score(entry):
        return _prefix_score(entry["email"]) + entry["source_score"]

    best = max(scored_emails, key=combined_score)
    return best["email"]


async def scrape_company_email(
    company_name: str,
    company_url: str = "",
    log_fn: Optional[Callable[[str], None]] = None,
) -> Optional[str]:
    """
    Improved email discovery (v2.1 — High Hit Rate):
    1. Resolve real company website via Google search
    2. Smart Playwright scan: expanded footer + nav links + contact pages + full HTML scan
    3. Fallback: HTTP scan of extended subpaths (Indian patterns)
    """
    import os

    def log(msg):
        logger.debug("[EmailScraper v2.1] %s", msg)
        if log_fn:
            log_fn(msg)

    serpapi_key = os.getenv("SERPAPI_KEY", "").strip()
    resolved_url = ""

    # ── Step 1: Resolve company website ──
    if _is_company_url(company_url):
        resolved_url = company_url.rstrip("/")
        log(f"  Using provided company_url: {resolved_url}")
    elif serpapi_key:
        log(f"  Searching Google for: {company_name}")
        found = await _google_find_company_website(company_name, serpapi_key)
        if found:
            resolved_url = found
            log(f"  Found website: {resolved_url}")
        else:
            log(f"  Google search didn't find website for {company_name}")

    if not resolved_url:
        # Last resort: slug-based guess
        slug = re.sub(r"[^a-z0-9]", "", company_name.lower().replace(" ", ""))
        if slug and len(slug) >= 3:
            resolved_url = f"https://www.{slug}.com"
            log(f"  Guessing URL: {resolved_url}")
        else:
            log(f"  No URL candidates for {company_name}")
            return None

    # ── Step 2: Smart Playwright scan (footer + contact pages + full HTML) ──
    log(f"  Smart scanning {resolved_url}")
    scored_emails = await _discover_emails_smart(resolved_url, company_name, log_fn=log)

    best = _best_email_scored(scored_emails)
    if best and (_prefix_score(best) >= 2 or any(e["source_score"] >= 15 for e in scored_emails if e["email"] == best)):
        log(f"  Found: {best} (confidence: {get_email_confidence(best)})")
        return best

    # ── Step 3: HTTP fallback with extended subpaths (Indian patterns) ──
    fallback_urls = [f"{resolved_url}{path}" for path in FALLBACK_SUBPATHS]
    # Deduplicate while preserving order
    seen_urls = set()
    unique_fallback = []
    for url in fallback_urls:
        if url not in seen_urls:
            seen_urls.add(url)
            unique_fallback.append(url)

    log(f"  HTTP fallback scan: {len(unique_fallback)} URLs")
    http_scored = await _http_quick_scan(unique_fallback)
    scored_emails.extend(http_scored)

    best = _best_email_scored(scored_emails)
    if best:
        log(f"  Found (fallback): {best} (confidence: {get_email_confidence(best)})")
    else:
        log(f"  No email found for {company_name}")

    return best
