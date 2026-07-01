import re
from io import BytesIO
from datetime import datetime

from pypdf import PdfReader

from app.schemas import LabReportParseResult


def _extract_value(pattern: str, text: str) -> float | None:
    match = re.search(pattern, text, flags=re.IGNORECASE)
    if not match:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def _extract_collected_at(text: str) -> datetime | None:
    # Prefer lab sample collection timestamp from report text.
    sample_match = re.search(
        r"Sample\s*Date\s*:\s*([0-9]{1,2}\s+[A-Za-z]{3},\s+[0-9]{4},\s+[0-9]{1,2}:[0-9]{2}\s*[ap]\.?m\.?)",
        text,
        flags=re.IGNORECASE,
    )
    report_match = re.search(
        r"Report\s*Date\s*:\s*([0-9]{1,2}\s+[A-Za-z]{3},\s+[0-9]{4},\s+[0-9]{1,2}:[0-9]{2}\s*[ap]\.?m\.?)",
        text,
        flags=re.IGNORECASE,
    )

    date_string = None
    if sample_match:
        date_string = sample_match.group(1)
    elif report_match:
        date_string = report_match.group(1)
    if not date_string:
        return None

    cleaned = date_string.lower().replace(".", "")
    for fmt in ("%d %b, %Y, %I:%M %p", "%d %b, %Y, %H:%M"):
        try:
            return datetime.strptime(cleaned, fmt)
        except ValueError:
            continue
    return None


def parse_lft_pdf(file_bytes: bytes) -> LabReportParseResult:
    reader = PdfReader(BytesIO(file_bytes))
    pages_text = []
    for page in reader.pages:
        page_text = page.extract_text() or ""
        pages_text.append(page_text)
    text = "\n".join(pages_text)
    collected_at = _extract_collected_at(text) or datetime.utcnow()

    bilirubin_total = _extract_value(
        r"(?:Total\s*Bilirubin|Bilirubin\s*Total)[\s\S]{0,120}?(\d+(?:\.\d+)?)\s*mg/dL",
        text,
    )
    bilirubin_direct = _extract_value(r"Direct\s*Bilirubin[\s\S]{0,80}?(\d+(?:\.\d+)?)\s*mg/dL", text)
    bilirubin_indirect = _extract_value(r"Indirect\s*Bilirubin[\s\S]{0,80}?(\d+(?:\.\d+)?)\s*mg/dL", text)
    alt = _extract_value(
        r"(?:SGPT|ALT|Alanine\s*Amino\s*Transferase)[\s\S]{0,160}?(\d+(?:\.\d+)?)\s*U/L",
        text,
    )
    ast = _extract_value(
        r"(?:SGOT|AST|Aspartate\s*Amino\s*Transferase)[\s\S]{0,180}?(\d+(?:\.\d+)?)\s*U/L",
        text,
    )
    alp = _extract_value(
        r"(?:Alkaline\s*Phosphatase|ALP)[\s\S]{0,120}?(\d+(?:\.\d+)?)\s*U/L",
        text,
    )
    total_proteins = _extract_value(r"Total\s*Proteins[\s\S]{0,80}?(\d+(?:\.\d+)?)\s*g/dL", text)
    albumin = _extract_value(r"Albumin[\s\S]{0,80}?(\d+(?:\.\d+)?)\s*g/dL", text)
    globulin = _extract_value(r"Globulin[\s\S]{0,80}?(\d+(?:\.\d+)?)\s*g/dL", text)
    alb_glob_ratio = _extract_value(r"Alb/Glo\s*Ratio[\s\S]{0,40}?(\d+(?:\.\d+)?)", text)

    return LabReportParseResult(
        collected_at=collected_at,
        bilirubin_total=bilirubin_total,
        bilirubin_direct=bilirubin_direct,
        bilirubin_indirect=bilirubin_indirect,
        alt=alt,
        ast=ast,
        alp=alp,
        total_proteins=total_proteins,
        albumin=albumin,
        globulin=globulin,
        alb_glob_ratio=alb_glob_ratio,
        notes="Parsed from uploaded LFT PDF",
    )
