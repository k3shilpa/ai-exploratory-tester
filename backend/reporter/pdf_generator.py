"""
PDF Report Generator
Creates professional PDF test reports with:
- AI-generated executive summary (via Groq)
- Test results charts
- Failed test details
- Deployment recommendation
"""
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from groq import AsyncGroq
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether
)
from reportlab.graphics.shapes import Drawing, Rect, String, Circle
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics import renderPDF

load_dotenv()

RESULTS_DIR = Path(os.getenv("RESULTS_DIR", "./data/results"))
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


async def generate_pdf_report(results: dict, url: str, testcases: list) -> Path:
    """Generate a full PDF test report with AI summary."""
    ai_summary = await _generate_ai_summary(results, url, testcases)

    output_path = RESULTS_DIR / f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    _build_pdf(output_path, results, url, testcases, ai_summary)
    return output_path


async def _generate_ai_summary(results: dict, url: str, testcases: list) -> dict:
    """Use Groq to generate an intelligent test summary."""
    client = AsyncGroq(api_key=os.getenv("GROQ_API_KEY"))

    prompt = f"""You are a QA lead. Write a professional test report summary.

Test Results:
- URL Tested: {url}
- Total Test Cases: {results.get('total', 0)}
- Passed: {results.get('passed', 0)}
- Failed: {results.get('failed', 0)}
- Pass Rate: {results.get('pass_rate', 0)}%
- Deployment Status: {results.get('deployment_status', 'unknown')}

Failed Areas:
{json.dumps(results.get('failed_scenarios', []), indent=2)}

Respond with JSON:
{{
  "executive_summary": "2-3 sentence summary of overall quality",
  "key_findings": ["finding 1", "finding 2", "finding 3"],
  "risk_assessment": "Low/Medium/High - brief explanation",
  "recommendations": ["action 1", "action 2", "action 3"],
  "conclusion": "1-2 sentences on deployment readiness"
}}"""

    try:
        response = await client.chat.completions.create(
            model=os.getenv("GROQ_MODEL", "llama-3.1-8b-instant"),
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=1024,
            response_format={"type": "json_object"},
            max_retries=0,
            timeout=10.0
        )
        return json.loads(response.choices[0].message.content)
    except Exception:
        return {
            "executive_summary": f"Automated testing completed for {url} with a {results.get('pass_rate', 0)}% pass rate.",
            "key_findings": ["Test execution completed successfully"],
            "risk_assessment": "Review failed scenarios for details",
            "recommendations": ["Address failed test scenarios before deployment"],
            "conclusion": results.get("deployment_message", ""),
        }



def _build_pdf(output_path: Path, results: dict, url: str, testcases: list, ai_summary: dict):
    """Build the PDF document using ReportLab."""
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=20*mm,
        leftMargin=20*mm,
        topMargin=20*mm,
        bottomMargin=20*mm,
    )

    styles = getSampleStyleSheet()
    _add_custom_styles(styles)

    story = []

    # ── Header ────────────────────────────────────────────────────────────────
    story.append(Paragraph("AI-Driven Exploratory Test Report", styles["ReportTitle"]))
    story.append(Paragraph(f"Generated: {datetime.now().strftime('%B %d, %Y %H:%M')}", styles["SubTitle"]))
    story.append(Paragraph(f"URL Tested: {url}", styles["SubTitle"]))
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#6366f1")))
    story.append(Spacer(1, 8*mm))

    # ── Deployment Status Banner ──────────────────────────────────────────────
    status = results.get("deployment_status", "unknown")
    status_colors = {
        "deployable": "#22c55e",
        "needs_improvement": "#f59e0b",
        "not_ready": "#ef4444",
    }
    status_labels = {
        "deployable": "✅ DEPLOYABLE",
        "needs_improvement": "⚠️ NEEDS IMPROVEMENT",
        "not_ready": "❌ NOT READY FOR DEPLOYMENT",
    }
    status_color = colors.HexColor(status_colors.get(status, "#6b7280"))
    status_label = status_labels.get(status, status.upper())

    status_table = Table(
        [[Paragraph(status_label, styles["StatusBanner"])]],
        colWidths=["100%"]
    )
    status_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), status_color),
        ("ROWPADDING", (0, 0), (-1, -1), 12),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("ROUNDEDCORNERS", [6]),
    ]))
    story.append(status_table)
    story.append(Spacer(1, 8*mm))

    # ── Summary Stats Table ───────────────────────────────────────────────────
    story.append(Paragraph("Test Results Summary", styles["SectionHeader"]))
    stats_data = [
        ["Metric", "Value"],
        ["Total Test Cases", str(results.get("total", 0))],
        ["Passed", str(results.get("passed", 0))],
        ["Failed", str(results.get("failed", 0))],
        ["Skipped", str(results.get("skipped", 0))],
        ["Pass Rate", f"{results.get('pass_rate', 0)}%"],
        ["Specifications Run", str(results.get("specs_executed", 0))],
    ]
    stats_table = Table(stats_data, colWidths=[90*mm, 80*mm])
    stats_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6366f1")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#f8fafc"), colors.white]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("ROWPADDING", (0, 0), (-1, -1), 8),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
    ]))
    story.append(stats_table)
    story.append(Spacer(1, 8*mm))

    # ── AI Executive Summary ──────────────────────────────────────────────────
    story.append(Paragraph("AI Executive Summary", styles["SectionHeader"]))
    story.append(Paragraph(ai_summary.get("executive_summary", ""), styles["BodyText"]))
    story.append(Spacer(1, 4*mm))

    if ai_summary.get("key_findings"):
        story.append(Paragraph("Key Findings:", styles["SubSectionHeader"]))
        for finding in ai_summary["key_findings"]:
            story.append(Paragraph(f"• {finding}", styles["BulletText"]))
    story.append(Spacer(1, 4*mm))

    story.append(Paragraph(f"Risk Assessment: {ai_summary.get('risk_assessment', '')}", styles["BodyText"]))
    story.append(Spacer(1, 8*mm))

    # ── Recommendations ───────────────────────────────────────────────────────
    if ai_summary.get("recommendations"):
        story.append(Paragraph("Recommendations", styles["SectionHeader"]))
        for i, rec in enumerate(ai_summary["recommendations"], 1):
            story.append(Paragraph(f"{i}. {rec}", styles["BulletText"]))
        story.append(Spacer(1, 8*mm))

    # ── Failed Scenarios ──────────────────────────────────────────────────────
    failed = results.get("failed_scenarios", [])
    if failed:
        story.append(Paragraph("Failed Scenarios", styles["SectionHeader"]))
        for scenario in failed[:15]:
            story.append(Paragraph(f"❌ {scenario}", styles["FailedItem"]))
        story.append(Spacer(1, 8*mm))

    # ── Conclusion ────────────────────────────────────────────────────────────
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0")))
    story.append(Spacer(1, 4*mm))
    story.append(Paragraph("Conclusion", styles["SectionHeader"]))
    story.append(Paragraph(ai_summary.get("conclusion", results.get("deployment_message", "")), styles["BodyText"]))
    story.append(Spacer(1, 4*mm))
    story.append(Paragraph(
        "Report generated by AI Exploratory Tester | Powered by Groq LLaMA3 + Gauge + Playwright",
        styles["Footer"]
    ))

    doc.build(story)


def _add_custom_styles(styles):
    styles.add(ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontSize=24,
        textColor=colors.HexColor("#1e1b4b"),
        spaceAfter=4,
    ))
    styles.add(ParagraphStyle(
        "SubTitle",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#6b7280"),
        spaceAfter=3,
    ))
    styles.add(ParagraphStyle(
        "SectionHeader",
        parent=styles["Heading2"],
        fontSize=14,
        textColor=colors.HexColor("#4338ca"),
        spaceBefore=8,
        spaceAfter=4,
    ))
    styles.add(ParagraphStyle(
        "SubSectionHeader",
        parent=styles["Normal"],
        fontSize=11,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#374151"),
        spaceAfter=3,
    ))
    styles.add(ParagraphStyle(
        "BulletText",
        parent=styles["Normal"],
        fontSize=10,
        leftIndent=12,
        spaceAfter=2,
    ))
    styles.add(ParagraphStyle(
        "FailedItem",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#dc2626"),
        leftIndent=8,
        spaceAfter=2,
    ))
    styles.add(ParagraphStyle(
        "StatusBanner",
        parent=styles["Normal"],
        fontSize=16,
        fontName="Helvetica-Bold",
        textColor=colors.white,
        alignment=1,
    ))
    styles.add(ParagraphStyle(
        "Footer",
        parent=styles["Normal"],
        fontSize=8,
        textColor=colors.HexColor("#9ca3af"),
        alignment=1,
    ))
