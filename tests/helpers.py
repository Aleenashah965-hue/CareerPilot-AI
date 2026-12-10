import os
import tempfile


def make_docx(text, path=None):
    import docx
    path = path or os.path.join(tempfile.mkdtemp(), "resume.docx")
    d = docx.Document()
    for line in text.split("\n"):
        d.add_paragraph(line)
    d.save(path)
    return path


def make_pdf(text, path=None):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    path = path or os.path.join(tempfile.mkdtemp(), "resume.pdf")
    c = canvas.Canvas(path, pagesize=A4)
    y = 800
    for line in text.split("\n"):
        c.drawString(50, y, line)
        y -= 16
        if y < 50:
            c.showPage(); y = 800
    c.save()
    return path


def make_blank_pdf(path=None):
    """A PDF with no text layer (simulates a scanned resume)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    path = path or os.path.join(tempfile.mkdtemp(), "scan.pdf")
    c = canvas.Canvas(path, pagesize=A4)
    c.rect(100, 100, 200, 200, fill=1)
    c.save()
    return path
