import io
import logging
import pandas as pd
from typing import List
from app.models.schemas import ExportRow

logger = logging.getLogger(__name__)


def rows_to_dataframe(rows: List[ExportRow]) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "Company": r.company or "",
            "Job Title": r.job_title or "",
            "Location": r.location or "",
            "Resume/JD Score": round(r.match_score, 1),
            "Matched Skills": r.matched_skills or "",
            "Missing Skills": r.missing_skills or "",
            "Company HR Email": r.contact_email or "",
            "Source": r.source or "",
            "Job URL": r.job_url or "",
        }
        for r in rows
    ])


def export_csv(rows: List[ExportRow]) -> bytes:
    df = rows_to_dataframe(rows)
    return df.to_csv(index=False).encode("utf-8")


def export_excel(rows: List[ExportRow]) -> bytes:
    df = rows_to_dataframe(rows)
    buffer = io.BytesIO()
    
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Job Matches")
        
        workbook = writer.book
        worksheet = writer.sheets["Job Matches"]
        
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter
        
        header_fill = PatternFill(start_color="1a1a2e", end_color="1a1a2e", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True, size=11)
        
        for col_idx, cell in enumerate(worksheet[1], 1):
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center")
            col_letter = get_column_letter(col_idx)
            worksheet.column_dimensions[col_letter].width = max(15, len(str(cell.value)) + 4)
        
        for row in worksheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(wrap_text=True)
    
    return buffer.getvalue()
