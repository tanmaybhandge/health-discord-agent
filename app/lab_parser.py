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


def parse_lft_pdf(file_bytes: bytes) -> LabReportParseResult:
    reader = PdfReader(BytesIO(file_bytes))
    pages_text = []
    for page in reader.pages:
        page_text = page.extract_text() or ""
        pages_text.append(page_text)
    text = "\n".join(pages_text)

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
        collected_at=datetime.utcnow(),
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
