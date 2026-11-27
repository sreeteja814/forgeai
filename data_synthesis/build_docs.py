"""Render the synthetic demo documents to PDF/CSV.  Usage: python data_synthesis/build_docs.py"""
import csv
import sys
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

sys.path.insert(0, str(Path(__file__).parent))
from hr_docs import HR_DOCS  # noqa: E402
from procurement_docs import CATALOGUE, CATALOGUE_COLUMNS, HARBOURLINE, POLICY, POSEIDON  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ST = getSampleStyleSheet()


def pdf(path: Path, doc):
    title, sub, sections = doc
    story = [Paragraph(title, ST["Title"]), Paragraph(sub, ST["Italic"]), Spacer(1, 12)]
    for h, body in sections:
        story += [Paragraph(h, ST["Heading3"]), Paragraph(body, ST["BodyText"]), Spacer(1, 6)]
    SimpleDocTemplate(str(path), pagesize=A4, title=title, author="Bluewake Marine Services (synthetic)").build(story)


def main():
    hr = ROOT / "demos/hr/docs"
    pr = ROOT / "demos/procurement/docs"
    hr.mkdir(parents=True, exist_ok=True)
    pr.mkdir(parents=True, exist_ok=True)
    for name, doc in HR_DOCS.items():
        pdf(hr / name, doc)
    pdf(pr / "Supplier_Terms_Poseidon_Marine.pdf", POSEIDON)
    pdf(pr / "Supplier_Terms_Harbourline_Engineering.pdf", HARBOURLINE)
    pdf(pr / "PRC-POL-02_Spares_Procurement_Policy.pdf", POLICY)
    with (pr / "spares_catalogue.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(CATALOGUE_COLUMNS)
        w.writerows(CATALOGUE)
    print("written:", sorted(p.name for p in hr.iterdir()), sorted(p.name for p in pr.iterdir()))


if __name__ == "__main__":
    main()
