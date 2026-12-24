"""Offline PDF incident and benchmark report generator using ReportLab."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config import get_settings


class PdfReportGenerator:
    """Creates clean, offline PDF summaries for wildfire runs and benchmarks."""

    def __init__(self) -> None:
        settings = get_settings()
        self.output_dir: Path = settings.data_path / "reports"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_summary_pdf(
        self,
        title: str,
        kpis: Dict[str, Any],
        notes: List[str] | None = None,
        prefix: str = "phoenix_summary",
    ) -> Path:
        """Render a structured A4 PDF report and return its local file path."""
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        file_path = self.output_dir / f"{prefix}_{stamp}.pdf"

        doc = SimpleDocTemplate(str(file_path), pagesize=A4)
        styles = getSampleStyleSheet()
        story = [
            Paragraph("PHOENIX X - Fireline Intelligence", styles["Title"]),
            Paragraph(title, styles["Heading2"]),
            Paragraph(
                f"Generated (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}",
                styles["Normal"],
            ),
            Spacer(1, 14),
        ]

        table_rows = [["Metric", "Value"]]
        for key, val in kpis.items():
            label = key.replace("_", " ").title()
            table_rows.append([label, str(val)])

        table = Table(table_rows, colWidths=[240, 220])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F2937")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(table)

        if notes:
            story.append(Spacer(1, 16))
            story.append(Paragraph("Key Operational Notes", styles["Heading3"]))
            for note in notes:
                story.append(Paragraph(f"- {note}", styles["Normal"]))

        doc.build(story)
        return file_path
