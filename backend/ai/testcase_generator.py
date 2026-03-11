"""
Test Case Generator Module
Uses Groq API (LLaMA3) + RAG context to generate human-like test cases
RAG context prevents hallucination by anchoring generation to real page data
"""
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv
from groq import AsyncGroq

load_dotenv(override=True)

TESTCASES_DIR = Path(os.getenv("TESTCASES_DIR", "./data/testcases"))
TESTCASES_DIR.mkdir(parents=True, exist_ok=True)

GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")


# ── BUG FIX 1: _category_to_prefix was called but never defined ──────────────
def _category_to_prefix(group_name: str) -> str:
    """Map a test group name to a short ID prefix."""
    mapping = {
        "form_tests":       "FORM",
        "input_tests":      "INP",
        "navigation_tests": "NAV",
        "button_tests":     "BTN",
        "select_tests":     "SEL",
    }
    return mapping.get(group_name, "TC")


async def generate_testcases(elements: dict, rag, emit: Callable = None) -> list:
    """
    Generate comprehensive test cases using Groq API + RAG context.
    Returns list of structured test case objects.
    """
    client = AsyncGroq(api_key=os.getenv("GROQ_API_KEY"))

    all_testcases = []
    meta = elements.get("metadata", {})
    url = meta.get("url", "")
    title = meta.get("title", "Website")

    test_groups = [
        ("form_tests",       _build_form_prompt,   elements.get("forms", [])),
        ("input_tests",      _build_input_prompt,  elements.get("input_fields", [])),
        ("navigation_tests", _build_nav_prompt,    elements.get("navigation_links", [])),
        ("button_tests",     _build_button_prompt, elements.get("buttons", [])),
        ("select_tests",     _build_select_prompt, elements.get("selects", [])),
    ]

    for group_name, prompt_builder, group_elements in test_groups:
        if not group_elements:
            continue

        if emit:
            await emit("generate", f"⚙️ Generating {group_name.replace('_', ' ')}...")

        rag_context = rag.query(group_name.replace("_", " "), k=4)
        context_text = "\n".join([r["content"] for r in rag_context])

        prompt = prompt_builder(url, title, group_elements, context_text)

        try:
            response = await client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[
                    {"role": "system", "content": _system_prompt()},
                    {"role": "user",   "content": prompt},
                ],
                temperature=0.2,
                max_tokens=4096,
                response_format={"type": "json_object"},
            )

            content = response.choices[0].message.content
            parsed = json.loads(content)
            group_cases = parsed.get("test_cases", [])

            category_prefix = _category_to_prefix(group_name)
            for idx, tc in enumerate(group_cases, start=1):
                tc["group"]  = group_name
                tc["id"]     = f"{category_prefix}_TC_{idx:03d}"
                tc["status"] = "pending"
                all_testcases.append(tc)

            if emit:
                await emit("generate", f"  ✓ {len(group_cases)} {group_name} generated")

        except Exception as e:
            if emit:
                await emit("generate", f"  ⚠️ Error generating {group_name}: {str(e)}", error=True)

    output = {
        "metadata": {
            "url":           url,
            "title":         title,
            "generated_at":  datetime.now().isoformat(),
            "total_count":   len(all_testcases),
        },
        "test_cases": all_testcases,
    }

    output_path = TESTCASES_DIR / f"testcases_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    output_path.write_text(json.dumps(output, indent=2))

    if emit:
        await emit("generate", f"💾 Saved {len(all_testcases)} test cases to {output_path.name}")

    return all_testcases


# ── BUG FIX 2: System prompt tightened to block JS expressions in JSON ────────
def _system_prompt() -> str:
    return """You are a senior QA engineer generating Gauge framework test cases.

OUTPUT FORMAT — return ONLY a valid JSON object, no prose, no markdown fences:
{
  "test_cases": [ ... ]
}

STRICT JSON RULES (violations cause parse failure):
- All values MUST be plain strings or numbers — NO JavaScript, NO .repeat(), NO function calls
- Boundary test data must be a literal string, e.g. "aaaaaaaaaa" (10 a's), NOT "a".repeat(10)
- Every string must be properly quoted and escaped
- No trailing commas, no comments

STEP RULES:
- "navigate" : target = "url",  value = RELATIVE path e.g. "/" or "/mortgage-calculator.html"
- "click"    : target = element name= attribute or visible button text (lowercase)
- "enter"    : target = field id or name attribute (camelCase), value = text to type
- "select"   : target = dropdown name attribute,   value = option text to select
- "check"    : target = checkbox id or name,       value = ""
- "verify_contains": target = "page", value = exact visible text on page (headings/labels only)
- NEVER use action "verify" — always use "verify_contains"
- NEVER use full URLs in navigate — use relative paths only

TEST CASE STRUCTURE — generate EXACTLY 4 per request:
1. "Happy Path: ..."  tag: happy_path — valid inputs, expected success
2. "Negative: ..."    tag: negative   — invalid/bad inputs, no crash expected
3. "Boundary: ..."    tag: boundary   — edge values using PLAIN STRINGS (empty "", "0", "999999", "aaaaaaaaaa")
4. "E2E: ..."         tag: e2e        — full flow ending with verify_contains of a real visible page heading"""


def _step_rules(url: str) -> str:
    return f"""STEP RULES (follow exactly):
- navigate : RELATIVE path only (e.g. "/", "/loan-calculator.html") — NOT the full URL
- click    : use name= attribute value — "x" for Calculate, "search" for Search, "clear" for Clear
- enter    : use field's HTML id or name (camelCase), e.g. "chouseprice", "calcSearchTerm"
- select   : use dropdown's HTML name attribute, e.g. "ccompound", "cstate"
- verify_contains : real visible page text only; SKIP in negative tests if result text is unknown
- Boundary values MUST be plain literal strings — never JavaScript expressions
- Base URL: {url}"""


# ── BUG FIX 3: Removed all duplicate function definitions ─────────────────────
# Each prompt builder now appears exactly once.

def _build_form_prompt(url: str, title: str, forms: list, context: str) -> str:
    limited = forms[:5]
    return f"""Website: {title} ({url})

RAG CONTEXT:
{context}

FORMS FOUND ON PAGE:
{json.dumps(limited, indent=2)}

{_step_rules(url)}

Generate EXACTLY 4 test cases for these forms:
1. "Happy Path: ..."  tags: [happy_path, form]  — fill all fields with valid data and click submit
2. "Negative: ..."    tags: [negative, form]    — enter invalid data (letters in number fields)
3. "Boundary: ..."    tags: [boundary, form]    — edge values: empty string "", "0", or "999999" — plain strings only
4. "E2E: ..."         tags: [e2e, form]         — full flow ending with verify_contains of a real page heading

Return ONLY the JSON object with a test_cases array."""


def _build_input_prompt(url: str, title: str, inputs: list, context: str) -> str:
    limited = inputs[:10]
    return f"""Website: {title} ({url})

RAG CONTEXT:
{context}

INPUT FIELDS FOUND:
{json.dumps(limited, indent=2)}

{_step_rules(url)}

Generate EXACTLY 4 test cases for these input fields:
1. "Happy Path: ..."  tags: [happy_path, input]  — valid values, click submit ("x"), success expected
2. "Negative: ..."    tags: [negative, input]    — invalid value (e.g. letters in a numeric field)
3. "Boundary: ..."    tags: [boundary, input]    — empty string "" or max-length literal "aaaaaaaaaaaaaaaaaaaaa"
4. "E2E: ..."         tags: [e2e, input]         — fill all fields, submit, verify_contains a real result label

Boundary values must be plain strings — never use JavaScript like "a".repeat(100).

Return ONLY the JSON object with a test_cases array."""


def _build_nav_prompt(url: str, title: str, nav_links: list, context: str) -> str:
    limited = nav_links[:20]
    return f"""Website: {title} ({url})

RAG CONTEXT:
{context}

NAVIGATION LINKS FOUND (first 20):
{json.dumps(limited, indent=2)}

{_step_rules(url)}

Generate EXACTLY 4 navigation test cases:
1. "Happy Path: ..."  tags: [happy_path, navigation]  — navigate to a valid internal link, verify page heading
2. "Negative: ..."    tags: [negative, navigation]    — navigate to a link that may return an error page
3. "Boundary: ..."    tags: [boundary, navigation]    — navigate to a deep or uncommon link in the list
4. "E2E: ..."         tags: [e2e, navigation]         — navigate through 2 pages and verify content on final page

Use RELATIVE paths derived from the links above (e.g. "/loan-calculator.html").
Return ONLY the JSON object with a test_cases array."""


def _build_button_prompt(url: str, title: str, buttons: list, context: str) -> str:
    limited = buttons[:15]
    return f"""Website: {title} ({url})

RAG CONTEXT:
{context}

BUTTONS FOUND:
{json.dumps(limited, indent=2)}

{_step_rules(url)}

Generate EXACTLY 4 button test cases:
1. "Happy Path: ..."  tags: [happy_path, buttons]  — click enabled button with valid form state
2. "Negative: ..."    tags: [negative, buttons]    — click button with empty/invalid form (no crash)
3. "Boundary: ..."    tags: [boundary, buttons]    — click "clear" to reset, then resubmit
4. "E2E: ..."         tags: [e2e, buttons]         — fill fields, click "x" (Calculate), verify_contains result

Note: Calculate buttons on calculator.net have name="x", so click target must be "x".
Return ONLY the JSON object with a test_cases array."""


def _build_select_prompt(url: str, title: str, selects: list, context: str) -> str:
    limited = selects[:10]
    return f"""Website: {title} ({url})

RAG CONTEXT:
{context}

DROPDOWNS/SELECTS FOUND:
{json.dumps(limited, indent=2)}

{_step_rules(url)}

Generate EXACTLY 4 dropdown test cases:
1. "Happy Path: ..."  tags: [happy_path, selects]  — select a valid option and submit with "x"
2. "Negative: ..."    tags: [negative, selects]    — submit without changing the dropdown (use default)
3. "Boundary: ..."    tags: [boundary, selects]    — select the first option, then the last option
4. "E2E: ..."         tags: [e2e, selects]         — select an option, submit, verify_contains real result text

Return ONLY the JSON object with a test_cases array."""