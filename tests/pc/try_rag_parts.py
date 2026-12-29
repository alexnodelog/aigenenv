# /// script
# requires-python = "==3.13.*"
# dependencies = ["python-hwpx==7.4.0", "rhwp-python==0.8.1", "kiwipiepy==0.26.0", "sqlite-vec==0.1.9",
#   "pypdfium2==5.16.0", "rapidocr==3.10.1", "onnxruntime==1.32.0", "pyyaml", "numpy"]
# ///
"""Do the document-search parts of rules/module-rag.md read real files on this system? No PC settings are changed.

    uv run tests/pc/try_rag_parts.py

Downloads public sample files and models, about 145 MB. Exit code 1 when a part fails.
"""
import multiprocessing as mp
import os
import sqlite3
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

LIB = "https://raw.githubusercontent.com/neolord0/hwplib/db5269ff723e88626403e3f2b7335ef77213b4f9/sample_hwp/"
RHWP = "https://raw.githubusercontent.com/edwardkim/rhwp/915ddb6e8aebd2ff147a14e280b38646f4939141/samples/"
HF = "https://huggingface.co/PaddlePaddle/"
REC = HF + "korean_PP-OCRv5_mobile_rec_onnx/resolve/5c6f574b8e2230adf4287b33e736d71b9fabd28e/"
LAYOUT = HF + "PP-DocLayoutV3_onnx/resolve/46bbdf188bb0a772c08aed74882ce7e51a8f1ea6/"


FREETYPE = "/usr/lib/x86_64-linux-gnu/libfreetype.so.6"  # rhwp-python's Linux wheel needs the system's own


def get(url: str) -> bytes:
    for wait in (10, 30, 60, 120, 0):  # a busy download site answers again a little later
        try:
            with urllib.request.urlopen(urllib.parse.quote(url, safe=":/"), timeout=120) as reply:
                return reply.read()
        except OSError:
            if not wait:
                raise
            time.sleep(wait)
    raise AssertionError


def convert(data: bytes, answer) -> None:
    import rhwp
    answer.send_bytes(rhwp.Document.from_bytes(data).to_hwpx_bytes())


def in_child(data: bytes) -> bytes:
    context = mp.get_context("spawn")
    here, there = context.Pipe(duplex=False)
    child = context.Process(target=convert, args=(data, there))
    child.start()
    there.close()
    try:
        return here.recv_bytes()
    finally:
        child.join(30)


def hwpx_text(data: bytes) -> str:
    from hwpx import HwpxDocument
    return "".join("".join(e.itertext()) for s in HwpxDocument.open(data).sections for e in s.element.iter()
                   if isinstance(e.tag, str) and e.tag.endswith("}t"))


def hwp5() -> None:
    assert "sssd" in hwpx_text(get(LIB + "basic/각주미주.hwp"))


def hwp3() -> None:
    assert len(hwpx_text(in_child(get(RHWP + "hwp3-sample19.hwp")))) > 600


def distribution() -> None:
    assert len(hwpx_text(in_child(get(LIB + "distribution.hwp")))) > 1500


def words() -> None:
    import kiwipiepy
    assert "예산" in [t.form for t in kiwipiepy.Kiwi().tokenize("예산을 집행했다")]


def vectors() -> None:
    import sqlite_vec
    db = sqlite3.connect(":memory:")
    db.enable_load_extension(True)
    sqlite_vec.load(db)
    db.execute("create virtual table v using vec0(e float[3])")
    db.execute("insert into v(rowid, e) values (1, ?)", (sqlite_vec.serialize_float32([1, 0, 0]),))
    found = db.execute("select rowid from v where e match ? and k = 1", (sqlite_vec.serialize_float32([1, 0, 0]),))
    assert found.fetchone() == (1,)
    db.execute("create virtual table t using fts5(x, tokenize='trigram')")


def ocr_and_layout() -> None:
    import numpy as np
    import onnxruntime
    import pypdfium2
    import yaml
    from rapidocr import RapidOCR
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        rec, chars, layout = (Path(folder) / n for n in ("rec.onnx", "chars.txt", "layout.onnx"))
        rec.write_bytes(get(REC + "inference.onnx"))
        letters = yaml.safe_load(get(REC + "inference.yml"))["PostProcess"]["character_dict"]
        chars.write_text("\n".join(letters), encoding="utf-8")
        layout.write_bytes(get(LAYOUT + "inference.onnx"))
        page = pypdfium2.PdfDocument(get(RHWP + "21868765_별표2_보건소_분장사무.pdf"))[0]
        image = page.render(scale=200 / 72).to_numpy()[:, :, :3]
        read = RapidOCR(params={"Rec.model_path": str(rec), "Rec.rec_keys_path": str(chars)})(image)
        assert "보건소" in "".join(read.txts)
        session = onnxruntime.InferenceSession(str(layout), providers=["CPUExecutionProvider"])
        small = np.asarray(page.render(scale=200 / 72).to_pil().convert("RGB").resize((800, 800)))[:, :, ::-1]
        out = session.run(None, {
            "image": (small / 255).astype("float32").transpose(2, 0, 1)[None],
            "im_shape": np.array([[800, 800]], "float32"),
            "scale_factor": np.array([[800 / image.shape[0], 800 / image.shape[1]]], "float32")})
        assert (out[0][:, 1] > 0.5).any()


def main() -> int:
    os.environ["HWPX_NO_UPDATE_CHECK"] = "1"
    if sys.platform == "linux":
        os.environ["LD_PRELOAD"] = FREETYPE  # read by the child, not by this process
    old = () if sys.platform == "darwin" else (hwp3, distribution)  # no build for macOS
    failed = 0
    for check in (hwp5, *old, words, vectors, ocr_and_layout):
        try:
            check()
            print(f"ok      {check.__name__}", flush=True)
        except Exception as error:
            failed += 1
            print(f"FAILED  {check.__name__}: {type(error).__name__}: {str(error)[:300]}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
