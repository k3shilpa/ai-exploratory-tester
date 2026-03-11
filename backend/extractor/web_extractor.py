"""
Web Extractor Module
Crawls up to MAX_PAGES pages with MAX_DEPTH depth limit.
Uses Playwright (sync mode in thread pool) + BeautifulSoup for parsing.
Extracts: input fields, forms, buttons, nav links, all clickables.
"""
import asyncio
import json
import os
import asyncio
import json
import os
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin, urlparse
import multiprocessing
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv()

EXTRACTED_DIR = Path(os.getenv("EXTRACTED_DIR", "./data/extracted"))
EXTRACTED_DIR.mkdir(parents=True, exist_ok=True)

MAX_PAGES = 10
MAX_DEPTH = 2


async def extract_elements(url: str, emit: Callable = None) -> dict:
    """
    Crawl up to MAX_PAGES pages starting from url, up to MAX_DEPTH deep.
    Runs the extraction in a separate multiprocessing Process to avoid ALL 
    Windows/FastAPI asyncio deadlocks with Playwright.
    Returns merged dict of all interactive elements across all pages.
    """
    import tempfile
    
    with tempfile.NamedTemporaryFile(delete=False, suffix=".json") as tmp:
        tmp_path = tmp.name

    # We must run this in a thread pool so we can wait for the Process to finish without blocking FastAPI
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _run_process_sync, url, tmp_path)
    
    with open(tmp_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    os.unlink(tmp_path)
    return data

def _run_process_sync(url: str, output_path: str):
    """Launch the separate process and wait for it."""
    ctx = multiprocessing.get_context("spawn")
    p = ctx.Process(target=_extract_process_target, args=(url, output_path))
    p.start()
    p.join()


def _extract_process_target(url: str, output_path: str):
    """The synchronous payload running in a completely isolated Process."""
    base_domain = urlparse(url).netloc
    queue = deque([(url, 0)])
    visited = set()
    all_pages_data = []

    with sync_playwright() as p:
        headless = os.getenv("HEADLESS", "false").lower() == "true"
        slow_mo = int(os.getenv("SLOW_MO", "500")) if not headless else 0
        browser = p.chromium.launch(headless=headless, slow_mo=slow_mo)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            user_agent="Mozilla/5.0 (compatible; AITester/1.0)"
        )

        while queue and len(visited) < MAX_PAGES:
            current_url, depth = queue.popleft()
            current_url = current_url.split("#")[0].rstrip("/")
            
            if current_url in visited:
                continue
            if urlparse(current_url).netloc != base_domain:
                continue

            visited.add(current_url)

            try:
                page = context.new_page()
                page.goto(current_url, wait_until="networkidle", timeout=20000)
                page.wait_for_timeout(1500)
                _auto_scroll(page)

                html_content = page.content()
                page_title = page.title()
                
                print(f"DEBUG HTML LENGTH: {len(html_content)}")
                
                soup = BeautifulSoup(html_content, "lxml")

                page_data = {
                    "url": current_url,
                    "title": page_title,
                    "depth": depth,
                    "input_fields": _extract_inputs(soup),
                    "forms": _extract_forms(soup),
                    "buttons": _extract_buttons(soup),
                    "navigation_links": _extract_nav_links(soup, current_url),
                    "all_links": _extract_all_links(soup, current_url),
                    "checkboxes": _extract_checkboxes(soup),
                    "selects": _extract_selects(soup),
                    "textareas": _extract_textareas(soup),
                    "playwright_interactive": _get_playwright_elements(page),
                }
                all_pages_data.append(page_data)

                if depth < MAX_DEPTH:
                    for link in page_data["all_links"]:
                        href = link.get("href", "")
                        abs_url = _resolve_url(href, current_url)
                        if (
                            abs_url
                            and abs_url not in visited
                            and urlparse(abs_url).netloc == base_domain
                            and len(visited) + len(queue) < MAX_PAGES * 2
                        ):
                            queue.append((abs_url, depth + 1))

                page.close()

            except Exception as e:
                print(f"ERROR EXTRACTING {current_url}: {e}")
                try:
                    page.close()
                except:
                    pass
                continue

        browser.close()

    elements = _merge_pages(all_pages_data, url)
    
    # Also save to the official directory
    output_final = EXTRACTED_DIR / f"extracted_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    output_final.write_text(json.dumps(elements, indent=2), encoding="utf-8")
    
    # Save to the temp file to pass back to the main process
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(elements, f)


def _merge_pages(pages: list, base_url: str) -> dict:
    """Merge elements from all crawled pages into a single structure."""
    merged = {
        "metadata": {
            "base_url": base_url,
            "pages_crawled": len(pages),
            "pages": [{"url": p["url"], "title": p["title"], "depth": p["depth"]} for p in pages],
            "extracted_at": datetime.now().isoformat(),
        },
        "input_fields": [],
        "forms": [],
        "buttons": [],
        "navigation_links": [],
        "all_links": [],
        "checkboxes": [],
        "selects": [],
        "textareas": [],
        "playwright_interactive": [],
        "all_elements": [],
    }

    seen_elements = set()

    for page in pages:
        page_url = page["url"]

        for key in ["input_fields", "forms", "buttons", "navigation_links",
                    "all_links", "checkboxes", "selects", "textareas", "playwright_interactive"]:
            for el in page.get(key, []):
                # Deduplicate by a fingerprint
                fingerprint = f"{key}|{el.get('name','')}{el.get('text','')}{el.get('id','')}{el.get('href','')}"
                if fingerprint not in seen_elements:
                    seen_elements.add(fingerprint)
                    el["_source_url"] = page_url  # tag which page it came from
                    merged[key].append(el)

    merged["all_elements"] = _flatten_elements(merged)
    return merged


def _auto_scroll(page):
    page.evaluate("""
        new Promise(resolve => {
            let total = 0;
            const dist = 300;
            const timer = setInterval(() => {
                window.scrollBy(0, dist);
                total += dist;
                if (total >= document.body.scrollHeight) {
                    clearInterval(timer);
                    window.scrollTo(0, 0);
                    resolve();
                }
            }, 80);
        });
    """)


def _resolve_url(href: str, base: str) -> str:
    if not href:
        return ""
    if href.startswith(("mailto:", "tel:", "javascript:", "#")):
        return ""
    try:
        return urljoin(base, href).split("#")[0].rstrip("/")
    except Exception:
        return ""


def _extract_inputs(soup):
    inputs = []
    for inp in soup.find_all("input"):
        if inp.get("type", "").lower() in ("hidden", "submit", "reset"):
            continue
        inputs.append({
            "tag": "input",
            "type": inp.get("type", "text"),
            "id": inp.get("id", ""),
            "name": inp.get("name", ""),
            "placeholder": inp.get("placeholder", ""),
            "required": inp.has_attr("required"),
            "label": _find_label(soup, inp.get("id", "")),
            "aria_label": inp.get("aria-label", ""),
            "class": " ".join(inp.get("class", [])),
        })
    return inputs


def _extract_forms(soup):
    forms = []
    for form in soup.find_all("form"):
        fields = []
        for field in form.find_all(["input", "select", "textarea", "button"]):
            fields.append({
                "tag": field.name,
                "type": field.get("type", ""),
                "id": field.get("id", ""),
                "name": field.get("name", ""),
                "placeholder": field.get("placeholder", ""),
                "required": field.has_attr("required"),
            })
        forms.append({
            "id": form.get("id", ""),
            "action": form.get("action", ""),
            "method": form.get("method", "GET").upper(),
            "fields": fields,
            "field_count": len(fields),
        })
    return forms


def _extract_buttons(soup):
    buttons = []
    for btn in soup.find_all("button"):
        buttons.append({
            "tag": "button",
            "type": btn.get("type", "button"),
            "id": btn.get("id", ""),
            "text": btn.get_text(strip=True),
            "aria_label": btn.get("aria-label", ""),
            "class": " ".join(btn.get("class", [])),
        })
    for inp in soup.find_all("input", type=["submit", "button", "reset"]):
        buttons.append({
            "tag": "input",
            "type": inp.get("type", ""),
            "id": inp.get("id", ""),
            "text": inp.get("value", ""),
            "aria_label": inp.get("aria-label", ""),
            "class": " ".join(inp.get("class", [])),
        })
    for el in soup.find_all(attrs={"role": "button"}):
        buttons.append({
            "tag": el.name,
            "type": "role-button",
            "id": el.get("id", ""),
            "text": el.get_text(strip=True),
            "aria_label": el.get("aria-label", ""),
            "class": " ".join(el.get("class", [])),
        })
    return buttons


def _extract_nav_links(soup, base_url):
    nav_links = []
    for nav in soup.find_all(["nav", "header"]) or [soup]:
        for a in nav.find_all("a", href=True):
            nav_links.append({
                "tag": "a",
                "text": a.get_text(strip=True),
                "href": a.get("href", ""),
                "aria_label": a.get("aria-label", ""),
                "class": " ".join(a.get("class", [])),
            })
    return nav_links


def _extract_all_links(soup, base_url):
    links = []
    for a in soup.find_all("a", href=True):
        links.append({
            "text": a.get_text(strip=True),
            "href": a.get("href", ""),
            "aria_label": a.get("aria-label", ""),
        })
    return links


def _extract_checkboxes(soup):
    checkboxes = []
    for inp in soup.find_all("input", type=["checkbox", "radio"]):
        checkboxes.append({
            "type": inp.get("type"),
            "id": inp.get("id", ""),
            "name": inp.get("name", ""),
            "value": inp.get("value", ""),
            "label": _find_label(soup, inp.get("id", "")),
            "checked": inp.has_attr("checked"),
        })
    return checkboxes


def _extract_selects(soup):
    selects = []
    for sel in soup.find_all("select"):
        options = [
            {"value": o.get("value", ""), "text": o.get_text(strip=True)}
            for o in sel.find_all("option")
        ]
        selects.append({
            "id": sel.get("id", ""),
            "name": sel.get("name", ""),
            "label": _find_label(soup, sel.get("id", "")),
            "options": options,
            "multiple": sel.has_attr("multiple"),
        })
    return selects


def _extract_textareas(soup):
    textareas = []
    for ta in soup.find_all("textarea"):
        textareas.append({
            "id": ta.get("id", ""),
            "name": ta.get("name", ""),
            "placeholder": ta.get("placeholder", ""),
            "required": ta.has_attr("required"),
            "label": _find_label(soup, ta.get("id", "")),
        })
    return textareas


def _get_playwright_elements(page):
    return page.evaluate("""
        (() => {
            const results = [];
            const selectors = [
                'a[href]', 'button', 'input:not([type="hidden"])',
                'select', 'textarea', '[role="button"]', '[role="link"]',
                '[role="menuitem"]', '[role="tab"]', '[onclick]',
                '[tabindex]:not([tabindex="-1"])'
            ];
            selectors.forEach(sel => {
                document.querySelectorAll(sel).forEach(el => {
                    const rect = el.getBoundingClientRect();
                    if (rect.width > 0 && rect.height > 0) {
                        results.push({
                            tag: el.tagName.toLowerCase(),
                            type: el.type || '',
                            id: el.id || '',
                            name: el.name || '',
                            text: (el.innerText || el.value || el.placeholder || '').slice(0, 100).trim(),
                            href: el.href || '',
                            role: el.getAttribute('role') || '',
                            ariaLabel: el.getAttribute('aria-label') || '',
                            visible: true,
                        });
                    }
                });
            });
            const seen = new Set();
            return results.filter(el => {
                const key = `${el.tag}|${el.id}|${el.text}`;
                if (seen.has(key)) return false;
                seen.add(key);
                return true;
            });
        })();
    """)


def _find_label(soup, element_id):
    if not element_id:
        return ""
    label = soup.find("label", attrs={"for": element_id})
    return label.get_text(strip=True) if label else ""


def _flatten_elements(elements):
    all_el = []
    for key in ["input_fields", "buttons", "navigation_links", "checkboxes", "selects", "textareas"]:
        for el in elements.get(key, []):
            el["_category"] = key
            all_el.append(el)
    return all_el