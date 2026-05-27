import pdfplumber
import io


def extract_text_from_pdf(uploaded_file) -> str:
    text_parts = []
    try:
        pdf_bytes = uploaded_file.read()
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages:
                try:
                    t = page.extract_text()
                    if t:
                        text_parts.append(t)
                except Exception:
                    continue
    except Exception as e:
        raise RuntimeError(f"Failed to open PDF: {e}")
    return "\n\n".join(text_parts)
