"""Generate the final AtmoSync presentation from verified project facts only."""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "deliverables" / "AtmoSync_Final_Presentation.pptx"
NAVY = RGBColor(9, 20, 43)
PANEL = RGBColor(20, 39, 73)
CYAN = RGBColor(86, 224, 222)
BLUE = RGBColor(129, 167, 255)
AMBER = RGBColor(255, 201, 105)
WHITE = RGBColor(241, 246, 255)
MUTED = RGBColor(190, 205, 232)


def set_background(slide) -> None:  # type: ignore[no-untyped-def]
    background = slide.background.fill
    background.solid()
    background.fore_color.rgb = NAVY


def add_text(
    slide, text: str, left: float, top: float, width: float, height: float, *, size: int = 18,
    color: RGBColor = WHITE, bold: bool = False, align: PP_ALIGN | None = None
) -> None:  # type: ignore[no-untyped-def]
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    paragraph = frame.paragraphs[0]
    paragraph.text = text
    paragraph.font.name = "Aptos"
    paragraph.font.size = Pt(size)
    paragraph.font.bold = bold
    paragraph.font.color.rgb = color
    if align is not None:
        paragraph.alignment = align


def add_title(slide, title: str, subtitle: str | None = None) -> None:  # type: ignore[no-untyped-def]
    add_text(slide, title, 0.7, 0.48, 12.0, 0.55, size=27, bold=True)
    if subtitle:
        add_text(slide, subtitle, 0.72, 1.1, 11.8, 0.35, size=11, color=CYAN, bold=True)
    rule = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.7), Inches(1.48), Inches(1.5), Inches(0.05))
    rule.fill.solid()
    rule.fill.fore_color.rgb = CYAN
    rule.line.fill.background()


def add_bullets(slide, items: list[str], *, left: float = 0.9, top: float = 1.8, width: float = 11.6, height: float = 4.8) -> None:  # type: ignore[no-untyped-def]
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    for index, item in enumerate(items):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = item
        paragraph.level = 0
        paragraph.font.name = "Aptos"
        paragraph.font.size = Pt(18)
        paragraph.font.color.rgb = WHITE
        paragraph.space_after = Pt(14)
        paragraph.bullet = True


def add_footer(slide, number: int) -> None:  # type: ignore[no-untyped-def]
    add_text(slide, "AtmoSync · Micro-Climate Arbitrage Analytics", 0.7, 7.05, 7.0, 0.2, size=8, color=MUTED)
    add_text(slide, str(number), 12.1, 7.02, 0.4, 0.2, size=8, color=MUTED, align=PP_ALIGN.RIGHT)


def add_panel(slide, title: str, body: str, left: float, top: float, width: float, height: float, accent: RGBColor = CYAN) -> None:  # type: ignore[no-untyped-def]
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = PANEL
    shape.line.color.rgb = accent
    shape.line.width = Pt(1.2)
    frame = shape.text_frame
    frame.clear()
    frame.margin_left = Inches(0.18)
    frame.margin_right = Inches(0.18)
    frame.margin_top = Inches(0.15)
    frame.vertical_anchor = MSO_ANCHOR.TOP
    heading = frame.paragraphs[0]
    heading.text = title
    heading.font.name = "Aptos"
    heading.font.size = Pt(15)
    heading.font.bold = True
    heading.font.color.rgb = accent
    body_paragraph = frame.add_paragraph()
    body_paragraph.text = body
    body_paragraph.font.name = "Aptos"
    body_paragraph.font.size = Pt(11)
    body_paragraph.font.color.rgb = WHITE
    body_paragraph.space_before = Pt(6)


def add_architecture_slide(prs: Presentation, number: int) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_background(slide)
    add_title(slide, "End-to-end architecture", "CONNECTED DESIGN + SAFE LOCAL DEMO")
    labels = [
        ("Python simulator", "Synthetic telemetry"),
        ("Kafka", "Stream topic"),
        ("Snowflake", "Immutable raw JSON"),
        ("dbt", "Health + arbitrage marts"),
        ("Superset", "Executive BI"),
        ("Alerts", "Opt-in Slack / email"),
    ]
    for index, (title, body) in enumerate(labels):
        left = 0.7 + (index % 3) * 4.2
        top = 2.0 + (index // 3) * 2.15
        add_panel(slide, title, body, left, top, 3.1, 1.2, [CYAN, BLUE, AMBER][index % 3])
        if index in (0, 1, 3, 4):
            add_text(slide, "→", left + 3.25, top + 0.38, 0.5, 0.3, size=23, color=CYAN, bold=True, align=PP_ALIGN.CENTER)
    add_text(slide, "Week 4 scheduler sequences publish → load → dbt → alert evaluation and records each run.", 0.9, 6.45, 11.4, 0.35, size=14, color=MUTED, align=PP_ALIGN.CENTER)
    add_footer(slide, number)


def main() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    slides: list[tuple[str, str, list[str]]] = [
        (
            "AtmoSync",
            "MICRO-CLIMATE ARBITRAGE ANALYTICS · FINAL PROJECT REVIEW",
            [
                "A four-week analytics project for perishable commodity containers.",
                "Turns telemetry into explainable Continue, Reroute, or Escalate decisions.",
                "Local demo uses deterministic synthetic data and mock commercial assumptions.",
            ],
        ),
        (
            "The business problem",
            "WHY MICRO-CLIMATE DATA MATTERS",
            [
                "Container-level temperature and humidity shifts can reduce quality before a shipment reaches its planned market.",
                "A delayed response can remove the financial benefit of rerouting perishable cargo.",
                "AtmoSync combines telemetry, quality assumptions, routes, and prices to make the decision visible early.",
            ],
        ),
        (
            "Weeks 1–3: data, analytics, and safeguards",
            "FOUNDATION TO DECISION SUPPORT",
            [
                "Week 1: simulator, Kafka producer, Snowflake raw-table/role design, and raw loader.",
                "Week 2: dbt typing/price enrichment and baseline Superset datasets/charts.",
                "Week 3: spoilage exposure, route feasibility, arbitrage margin, stress testing, evidence exports, and manual-escalation guardrails.",
            ],
        ),
        (
            "Decision logic",
            "EXPLAINABLE, POLICY-BOUND, AND NON-EXECUTING",
            [
                "Exposure above commodity temperature/humidity limits reduces estimated remaining shelf life.",
                "A market must meet the selected shelf-life buffer before it can be automatically selected.",
                "A secondary destination must also meet the value-gain threshold; otherwise the system continues or escalates for manual review.",
            ],
        ),
        (
            "Week 4: automated ELT and performance",
            "CONNECTED ORCHESTRATION AND SNOWFLAKE SERVING",
            [
                "Interval scheduler and pipeline order: Kafka publish → Snowflake load → dbt build → alert evaluation.",
                "A bounded live scheduler cycle published 12 uniquely identified events, loaded them, and completed dbt successfully.",
                "Clustering, supported materialized-view DDL, query tags, and the incremental health mart were executed on the trial account.",
            ],
        ),
        (
            "Week 4: alerts and BI",
            "ACTIONABLE WITHOUT UNSAFE AUTOMATION",
            [
                "Alerts are issued only for policy-qualified reroutes or escalations and use cooldown deduplication.",
                "One Snowflake-sourced ESCALATE alert was sent to an authorised Mailtrap SMTP sandbox; its immediate duplicate was suppressed.",
                "The final Superset dashboard covers route history, temperature changes, live health, risk, spoilage metrics, financial opportunities, and rerouting destinations.",
            ],
        ),
        (
            "Verification results",
            "ACTUAL RESULTS RECORDED ON 12 DECEMBER 2026",
            [
                "33 automated tests passed; Kafka and Superset were healthy under Docker Compose.",
                "A 300-event Kafka burst reconciled to 300 Snowflake RAW rows with validator and loader lag at zero; connected dbt passed 36 tasks.",
                "Three Snowflake roles, clustering/materialized-view checks, eight Superset charts, and controlled SMTP delivery with duplicate suppression passed.",
            ],
        ),
        (
            "Final demonstration",
            "WHAT THE EVALUATOR CAN SEE TODAY",
            [
                "Open localhost:8088 for the connected Apache Superset executive dashboard, or localhost:8000 for the synthetic decision workflow.",
                "Show route history, temperature trends, live health, at-risk containers, financial opportunity, and reroute recommendation views.",
                "Use the evaluation record and connected-validation evidence to explain the bounded Kafka, Snowflake, dbt, scheduler, and alert results honestly.",
            ],
        ),
    ]

    for index, (title, subtitle, bullets) in enumerate(slides[:3], start=1):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        set_background(slide)
        add_title(slide, title, subtitle)
        add_bullets(slide, bullets)
        add_footer(slide, index)

    add_architecture_slide(prs, 4)

    for index, (title, subtitle, bullets) in enumerate(slides[3:], start=5):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        set_background(slide)
        add_title(slide, title, subtitle)
        add_bullets(slide, bullets)
        add_footer(slide, index)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
