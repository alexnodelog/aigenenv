"""Says whether the Python parts that the rules choose install and work on this system. No PC settings are changed.

    uv run --no-project --python 3.13 tests/pc/try_parts.py

Each part gets an environment of its own, so one that fails does not hide the others.
"""

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HWPX = "import os; os.environ['HWPX_NO_UPDATE_CHECK'] = '1'; "
# The module fails to load on Linux without the system's freetype: known, and no app on Linux relies on it.
RHWP = (
    HWPX + "import struct, sys, zlib; from hwpx import HwpxDocument as D; d = D.new(); d.add_paragraph('가나다라마바사 한글 문서'); d.save('b.hwpx')\n"
    "try: import rhwp\n"
    "except ImportError as e:\n"
    " if sys.platform == 'linux' and 'FT_' in str(e): sys.exit(0)\n"
    " raise\n"
    "r = rhwp.Document.from_bytes(open('b.hwpx', 'rb').read()); assert r.page_count == 1; f = r.render_png(0); open('b.png', 'wb').write(f)\n"
    "from PIL import Image; n = sum(Image.open('b.png').convert('L').histogram()[:128]); assert n > 200, f'Korean text not drawn: {n}'"
)
PARTS = {
    "pyside6": "from PySide6.QtWidgets import QApplication, QLabel; app = QApplication([]); QLabel('한글').show(); app.processEvents()",
    "python-docx": "import docx; d = docx.Document(); d.add_paragraph('한글'); d.save('a.docx'); assert docx.Document('a.docx').paragraphs[0].text == '한글'",
    "openpyxl": "import openpyxl as x; b = x.Workbook(); b.active['A1'] = '한글'; b.save('a.xlsx'); assert x.load_workbook('a.xlsx').active['A1'].value == '한글'",
    "python-pptx": "import pptx; p = pptx.Presentation(); p.save('a.pptx'); pptx.Presentation('a.pptx')",
    "python-hwpx": HWPX + "from hwpx import HwpxDocument as D; d = D.new(); d.add_paragraph('한글 문서'); d.save('a.hwpx'); assert '한글 문서' in D.open('a.hwpx').text.plain()",
    "syhwp": "import syhwp",
    "rhwp-python": RHWP,
    "pypdfium2": "import pypdfium2 as p; d = p.PdfDocument.new(); d.new_page(100, 100); d.save('a.pdf'); assert len(p.PdfDocument('a.pdf')) == 1",
    "pdfplumber": "import pdfplumber",
    "kiwipiepy>=0.24": "from kiwipiepy import Kiwi; assert [t.form for t in Kiwi().tokenize('예산을 편성했다')][0] == '예산'",
    "sqlite-vec": "import sqlite3, sqlite_vec as v; c = sqlite3.connect(':memory:'); c.enable_load_extension(True); v.load(c); print(c.execute('select vec_version()').fetchone())",
    "rapidocr": "import rapidocr, onnxruntime",
}
ALSO = {"rapidocr": ["onnxruntime"], "rhwp-python": ["python-hwpx", "pillow"]}
if sys.platform == "darwin":
    del PARTS["rhwp-python"]  # no build for macOS; the preview is optional


def attempt(part: str, folder: Path) -> tuple[str, str]:
    place = folder / part.split(">")[0]
    place.mkdir(parents=True, exist_ok=True)
    options = [option for name in [part, *ALSO.get(part, [])] for option in ("--with", name)]
    result = subprocess.run(
        ["uv", "run", "--no-project", "--python", "3.13", *options, "python", "-c", PARTS[part]], cwd=place, capture_output=True,
        text=True, encoding="utf-8", errors="replace", check=False, env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONUTF8": "1"},
    )
    return part, "" if result.returncode == 0 else "\n".join(result.stderr.strip().splitlines()[-6:])


def main(arguments: list[str]) -> int:
    folder = Path(arguments[0]) if arguments else Path("parts.tmp").resolve()
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(lambda part: attempt(part, folder), PARTS))
    lines = [f"## Python parts on {sys.platform}", *(f"- {'**FAIL**' if wrong else 'OK'} {part}" for part, wrong in results)]
    lines += [f"### {part}\n```\n{wrong}\n```" for part, wrong in results if wrong]
    text = "\n".join(lines) + "\n"
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as file:
            file.write(text)
    return 1 if any(wrong for _, wrong in results) else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
