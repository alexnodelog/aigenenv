---
name: rag-setup
description: Add document search to a project under module-rag — install and pin the parsers, kiwipiepy, sqlite-vec, RapidOCR and ONNX Runtime, fetch the OCR and layout models, load sqlite-vec on each connection, build the Korean keyword index and the vector query, read HWP and HWPX files with their tables, notes and pictures, convert HWP 3 and distribution files, run parsers in watched child processes, install the network guard, and put it into the build, --self-check and CI. Use before a document-search project is planned, or when the planner returns BLOCKED for a missing "Evaluation:" or "Advanced:" line; when its first task starts (S0); when a parser, kiwipiepy, sqlite-vec, rapidocr or onnxruntime is added or upgraded; when editing adapters/netguard.py, children.py, words_kiwi.py, ocr_onnx.py or the document-search lines of installer/<app>.spec; or when the built app fails with "vec0" "cannot open shared object file", cannot find kiwipiepy_model or a RapidOCR file, or tries to download a model.
---

# rag-setup

Procedures for `rules/module-rag.md` §2, §3, §4.1, §4.2, §4.4, §4.6 and §5. The rules stay
there; this file says how. The general build, packaging and CI procedures are in
`pyside-release`, `python-web-release` and `web-api-release`. Pin every version exactly in the
project; this file names none.

The code below was run on Linux with Python 3.12. On another OS the self-check (§9) is what
shows that it works.

At the start of a project do §11 first.

## 1. Add the dependencies

Adding a dependency is approved by the human first (`GLOBAL_RULES.md` §4). Add only what the
current stage needs:

| Stage | Command |
|---|---|
| S0, PC | `uv add "sqlite-vec==<version>" "kiwipiepy==<version>" "pypdfium2==<version>" "python-docx==<version>" "psutil==<version>"` |
| S0, server | The same, adding `"pgvector==<version>"`. `sqlite-vec` stays: development and tests use SQLite |
| S1 | `uv add "python-hwpx==<version>" "rhwp-python==<version>; sys_platform != 'darwin'" "pdfplumber==<version>" "openpyxl==<version>" "python-pptx==<version>" "lxml==<version>"` |
| S10 | `uv add "rapidocr==<version>" "onnxruntime==<version>"` |
| S10, source code (rule §4.16) | `uv add "tree-sitter==<version>"` and one package per language, such as `tree-sitter-python` or `tree-sitter-java` |
| S11, PC | `uv add "watchdog==<version>"` |

- `kiwipiepy` MUST be 0.24 or later: up to 0.23.2 it is LGPL. After adding it, read the licence:
  `uv run python -c "import importlib.metadata as m; print(m.metadata('kiwipiepy').get('License-Expression'))"`
  prints `Apache-2.0`.
- None of these needs a C compiler. If `uv sync` starts compiling, there is no wheel for this OS or
  Python version: stop and report it.
- With a graphics card (S10, S11): exactly one of `onnxruntime`, `onnxruntime-gpu` (NVIDIA),
  `onnxruntime-openvino` (Intel) and `onnxruntime-windowsml` is installed, never two: they share one import
  name. The app checks that the card's provider is in `onnxruntime.get_available_providers()`,
  falls back to the CPU, and shows which one is used.
- `rapidocr` brings `opencv-python-headless`. Do not add `opencv-python` beside it.

## 2. The shipped OCR and layout models (rule §5, stage S10)

1. The human opens the developer's own pages on Hugging Face, organization `PaddlePaddle`: the Korean
   recognition model (name starts with `korean_PP-OCR` and ends with `_onnx`) and the layout model
   (`PP-DocLayoutV3_onnx`). A copy under another account is not used.
2. Record in `DECISIONS.md` for each: page, full commit, file names, SHA-256 of each file as the page
   shows it, licence.
3. Write `scripts/fetch_models.py`, standard library only, and `scripts/models.json` with the recorded
   addresses at the pinned commit and their SHA-256. The script downloads into `models/` (gitignored),
   compares every hash, and exits non-zero on a difference. It runs on the development PC and in CI,
   never in the app: `uv run scripts/fetch_models.py`. The fence of the coding agent may refuse the
   download; then the human runs it.
4. The recognition model needs its character list. Either the ONNX file carries it, or the developer's
   configuration file does; in the second case the project writes it to `korean_dict.txt`, one
   character per line in the given order, and ships it.
5. Always pass both paths. Without them RapidOCR downloads at first use:

```python
from rapidocr import RapidOCR


def korean_ocr(recognition: str, characters: str) -> RapidOCR:
    return RapidOCR(params={
        "Rec.model_path": recognition,
        "Rec.rec_keys_path": characters,
        "Global.log_level": "error",
    })
```

RapidOCR loads a model at the first picture, not when it is created, so a missing file shows only
then. The app checks that both files exist and match their hashes before creating it. The detection
and orientation models come inside the `rapidocr` package. The recognition model inside it does not
know Korean and returns almost none of it, so a missing path is a defect, not a lower quality.

**Layout model.** Input `image`: the page as BGR, resized to 800 × 800 without keeping its shape, divided by 255, as
`1 × 3 × 800 × 800` float32; `im_shape`: `[[800, 800]]`; `scale_factor`: `[[800 / height, 800 / width]]`. The first output has
one row per region: class number, score, left, top, right, bottom, reading position. Keep scores from 0.5, drop a
region lying mostly inside a larger one, sort by reading position, and read each region with a margin of
6 pixels. The class names are the `label_list` of the developer's `inference.yml`; `image` and `chart` go to
the picture description of rule §4.2, `seal` is marked as a seal.

Render PDF pages at 200 dpi for both models. Expect 3 to 20 seconds a page on a processor.

## 3. sqlite-vec on every connection (rule §4.6)

This goes in the adapter that creates the `Engine`. A load failure MUST NOT escape the event: an
exception raised there makes every connection fail, and the rest of the app has to keep working.

```python
import sqlite_vec
from sqlalchemy import event


class VecStatus:
    """Read by the application to switch vector search off and say why."""
    error: str | None = None


def install_vec_loader(engine, status: VecStatus) -> None:
    @event.listens_for(engine, "connect")
    def _load_vec(dbapi_conn, _record):
        try:
            dbapi_conn.enable_load_extension(True)
        except Exception as exc:  # noqa: BLE001 — loading was never on; nothing to undo
            status.error = status.error or repr(exc)
            return
        try:
            sqlite_vec.load(dbapi_conn)
        except Exception as exc:  # noqa: BLE001 — every load failure is caught
            status.error = status.error or repr(exc)
        finally:
            # Not caught: a connection that cannot switch loading off must fail.
            dbapi_conn.enable_load_extension(False)
```

`status.error` is never cleared before the app restarts. `AttributeError` means this Python's
`sqlite3` cannot load extensions; `OperationalError` that the file is missing or refused.

A migration creates the table. The permission label is a column of it, so the search itself
applies it:

```sql
CREATE VIRTUAL TABLE chunk_vectors USING vec0(
  chunk_id INTEGER PRIMARY KEY,
  embedding FLOAT[<dimension>],
  permission TEXT
);
```

```python
def nearest(conn, vector: list[float], labels: list[str], k: int):
    marks = ",".join("?" * len(labels))  # only question marks, never a value
    return conn.execute(
        "SELECT chunk_id, distance FROM chunk_vectors "
        f"WHERE embedding MATCH ? AND k = ? AND permission IN ({marks})",  # noqa: S608
        (sqlite_vec.serialize_float32(vector), k, *labels),
    ).fetchall()
```

- The condition stands in the same `WHERE` as `MATCH`. In an outer query it is applied after the `k`
  nearest are chosen and can leave none.
- `k` is at most 4,096.
- `vec0` tables have no foreign keys: removing a document deletes its rows here by explicit statement,
  in the same transaction as its chunks.
- PostgreSQL: the same condition in the `WHERE` of the `ORDER BY embedding <=> :vector` query. Exact
  search until the measured time needs an index. With an `hnsw` index run
  `SET LOCAL hnsw.iterative_scan = strict_order` in the same transaction: without it filtered results can
  come back short. Test the count.

## 4. The Korean keyword index (rule §4.6)

`adapters/words_kiwi.py`:

```python
from kiwipiepy import Kiwi

# Nouns, foreign words, numbers, roots, verbs, adjectives; endings and particles are dropped.
_KEEP = ("N", "SL", "SN", "SH", "XR", "VV", "VA", "W_")


class KiwiWords:
    """Loaded once per process, on a worker: it takes seconds and about 550 MB."""

    def __init__(self, user_words: list[str]) -> None:
        self._kiwi = Kiwi()
        for word in user_words:
            self._kiwi.add_user_word(word, "NNP")

    def words(self, text: str) -> list[str]:
        return [t.form.lower() for t in self._kiwi.tokenize(text) if t.tag.startswith(_KEEP)]


def match_any(words: list[str]) -> str:
    """An FTS5 query of quoted words: no word can act as an operator."""
    return " OR ".join('"' + w.replace('"', '""') + '"' for w in words)
```

- Index: `CREATE VIRTUAL TABLE chunk_words USING fts5(words)`, one row per chunk with
  `" ".join(words(text))`, `rowid` = chunk ID.
- Search: `WHERE chunk_words MATCH ?` with `match_any(words(question))`, ordered by
  `bm25(chunk_words)`, joined to the chunk table for the permission condition. An empty list of
  words means no keyword search, not an empty query.
- The three-character index is a second table, `fts5(text, tokenize='trigram')`, over the original text.
  It is asked only with pieces of three characters or more; a shorter one returns nothing without
  an error.
- The dictionary file's words go into `user_words` at start. Its version is part of the index recipe.
- PostgreSQL: `to_tsvector('simple', <words joined by spaces>)`, and `plainto_tsquery('simple', …)`
  for each word joined with `||`. Never the raw Korean text.

## 5. HWP and HWPX files (rule §4.2)

python-hwpx opens both formats from bytes as one tree. This walks the tree in reading order, so a table, a
footnote, a text box or a picture keeps its place:

```python
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field

from hwpx import HwpxDocument

_AROUND = {"footNote": "footnote", "endNote": "footnote", "header": "header", "footer": "footer",
           "drawText": "text box", "hiddenComment": "comment", "caption": "caption"}
_NOT_READ = {"ole", "chart", "video", "textart"}


@dataclass
class HwpBlock:
    kind: str                   # paragraph, table, equation, picture, or a value of _AROUND
    paragraph: int              # number of the top-level paragraph, counted over the document
    text: str = ""
    cells: list[tuple[int, int, int, int, str]] = field(default_factory=list)  # row, column, spans, text
    picture: bytes = b""


def read_hwp(data: bytes) -> tuple[list[HwpBlock], Counter[str]]:
    """The blocks of an HWP 5 or HWPX file in reading order, and what could not be read."""
    document = HwpxDocument.open(data)
    unread: Counter[str] = Counter()
    if (report := document.conversion_report) is not None:
        for lost in (report.unconverted, report.dropped, report.damaged):
            unread.update(dict(lost))
    pictures = {name.rsplit("/", 1)[-1].rsplit(".", 1)[0]: name
                for name in document.package.part_names() if name.startswith("BinData/")}
    blocks: list[HwpBlock] = []
    number = 0
    for section in document.sections:
        for paragraph in section.element:
            if _name(paragraph) == "p":
                number += 1
                blocks += _paragraph(paragraph, "paragraph", number, document, pictures, unread)
    return blocks, unread


def _name(element) -> str:
    return element.tag.rsplit("}", 1)[-1] if isinstance(element.tag, str) else ""


def _paragraph(paragraph, kind, number, document, pictures, unread) -> Iterator[HwpBlock]:
    text: list[str] = []
    inside: list[HwpBlock] = []

    def walk(element) -> None:
        name = _name(element)
        if name == "t":
            text.append("".join(element.itertext()))
        elif name == "compose":     # characters drawn over each other
            text.append(element.get("composeText", ""))
        elif name == "dutmal":      # a word with a small note above it
            words = [e.text for e in element if _name(e) in ("mainText", "subText") and e.text]
            text.append(words[0] + "".join(f"({word})" for word in words[1:]) if words else "")
        elif name == "tbl":
            inside.extend(_table(element, number, document, pictures, unread))
        elif name == "equation":
            script = next((e.text or "" for e in element.iter() if _name(e) == "script"), "")
            inside.append(HwpBlock("equation", number, script))
        elif name == "pic":
            image = next((e for e in element.iter() if _name(e) == "img"), None)
            part = pictures.get(image.get("binaryItemIDRef", "")) if image is not None else None
            if part is None:
                unread["picture"] += 1
            else:
                inside.append(HwpBlock("picture", number, picture=document.package.read(part)))
            for child in element:
                if _name(child) == "caption":
                    walk(child)
        elif name in _AROUND:
            for part in element.iter():
                if _name(part) == "subList":
                    for child in part:
                        inside.extend(_paragraph(child, _AROUND[name], number, document, pictures, unread))
                    break
        else:
            if name in _NOT_READ:
                unread[name] += 1
            for child in element:
                walk(child)

    for run in paragraph:
        walk(run)
    if joined := "".join(text).strip():
        yield HwpBlock(kind, number, joined)
    yield from inside


def _table(table, number, document, pictures, unread) -> Iterator[HwpBlock]:
    block, nested, row_number = HwpBlock("table", number), [], -1
    for row in table:
        row_number += _name(row) == "tr"
        if _name(row) == "caption":
            for paragraph in row.iter():
                if _name(paragraph) == "p":
                    nested.extend(_paragraph(paragraph, "caption", number, document, pictures, unread))
        cells = [cell for cell in row if _name(cell) == "tc"] if _name(row) == "tr" else []
        for order, cell in enumerate(cells):
            part = {_name(child): child for child in cell}
            lines = []
            for paragraph in part.get("subList", ()):
                for found in _paragraph(paragraph, "paragraph", number, document, pictures, unread):
                    if found.kind == "paragraph":
                        lines.append(found.text)
                    else:
                        nested.append(found)
            place, span = part.get("cellAddr", {}), part.get("cellSpan", {})
            block.cells.append((int(place.get("rowAddr", row_number)), int(place.get("colAddr", order)),
                                int(span.get("rowSpan", 1)), int(span.get("colSpan", 1)), "\n".join(lines)))
    yield block
    yield from nested


def convert_old(data: bytes) -> bytes:
    """HWP 3 and distribution files as HWPX bytes, for read_hwp. Pictures may be lost."""
    import rhwp

    return rhwp.Document.from_bytes(data).to_hwpx_bytes()
```

- `HWPX_NO_UPDATE_CHECK=1` is set in the environment before anything imports `hwpx`, children included: importing it
  asks pypi.org for a newer version otherwise.
- `unread` goes to the index status. A file that raises is listed as failed with the reason.
- Pillow cannot open every picture (`WMF`, `EMF`): those are listed as not read too.
- Nested tables follow the table they stand in. Reading order inside a drawing is the order in the file.
- **Which file is old**: HWP 3 starts with the bytes `HWP Document File V3`. For a distribution file `read_hwp` raises
  `Hwp5Error` with "distribution". Only these two go to `convert_old`, then to `read_hwp`; the status then
  says that pictures may be missing. With a password nothing helps: the file is listed.
- `convert_old` loads native code, so it runs in the parser child (§6) like every parser, never in the app itself.
- macOS has no wheel of rhwp-python: there old files are listed as "save again as HWPX".
- On Linux the wheel of rhwp-python 0.8.1 fails to load with `undefined symbol: FT_Palette_Data_Get`. Start that
  child with `LD_PRELOAD` set to the system's `libfreetype.so.6` (package `libfreetype6`). If it still does not
  load, old files are listed as "save again as HWPX" and everything else goes on.

## 6. Parsers in a child process (rule §4.2)

`adapters/children.py`:

```python
import multiprocessing as mp
import pickle
import time

import psutil


class ChildFailed(Exception):
    """The child hung, died, sent too much or used too much memory; it has been stopped."""


def _stop(proc) -> None:
    """Never raises: it runs in cleanup, where it must not hide the first error."""
    if proc is None:
        return
    try:
        if proc.is_alive():
            proc.terminate()
            proc.join(2)
            if proc.is_alive():
                proc.kill()
                proc.join(2)
    except Exception:  # noqa: BLE001 — a process that never started, or already reaped
        pass


def run_once(target, payload, *, timeout, rss_limit, max_bytes, interval=0.2):
    """Run target(conn, payload) in a new child and return the one message it sends."""
    ctx = mp.get_context("spawn")
    proc = recv = send = None
    try:
        recv, send = ctx.Pipe(duplex=False)
        proc = ctx.Process(target=target, args=(send, payload), daemon=True)
        proc.start()
        send.close()
        watched = psutil.Process(proc.pid)
        deadline = time.monotonic() + timeout
        while True:
            if recv.poll(interval):
                try:
                    return pickle.loads(recv.recv_bytes(max_bytes))
                except OSError:  # longer than max_bytes: refused before it is unpickled
                    raise ChildFailed(f"message over {max_bytes} bytes") from None
                except EOFError:  # the child died: a closed pipe polls as readable
                    raise ChildFailed("exited without an answer") from None
            if not proc.is_alive():
                raise ChildFailed(f"exited with {proc.exitcode}")
            try:
                if watched.memory_info().rss > rss_limit:
                    raise ChildFailed("memory limit")
            except psutil.NoSuchProcess:
                raise ChildFailed("exited") from None
            if time.monotonic() > deadline:
                raise ChildFailed("time limit")
    finally:
        _stop(proc)
        for conn in (recv, send):
            if conn is not None:
                conn.close()
```

- `target` is a function at module level of its own module: `spawn` imports it in the child. Its first
  statement is `install_network_guard()`.
- Limits are checked once per interval, so a result just after the time limit is still accepted and
  memory can pass its limit between two checks. On Linux the child may also set
  `resource.RLIMIT_AS`; it limits reserved address space, not memory in use, so it is set well above
  `rss_limit`.
- A parser child starts for each document. OCR of a document with many pictures stays in one child, so
  the model is loaded once per document.
- `ChildFailed` marks that document as failed and the next one continues.
- Under PyInstaller the entry point calls `multiprocessing.freeze_support()` first (`pyside-release`
  §3.3), or each child starts the whole app again.

## 7. Network guard (`module-ai-api.md` §4.9, PC archetypes)

`adapters/netguard.py`, installed by the first statements of the entry script, before any other import:

```python
import ipaddress
import socket
import threading

_AF_UNIX = getattr(socket, "AF_UNIX", None)
_real = {name: getattr(socket, name) for name in (
    "getaddrinfo", "gethostbyname", "gethostbyname_ex", "gethostbyaddr", "getnameinfo")}
_bound: set[tuple] = set()            # endpoints this process bound itself
_registered: set[tuple[str, int]] = set()  # (host, port) of the accepted connections
_resolved: dict[tuple[str, int], tuple[str, int]] = {}  # address -> registered pair
_lock = threading.Lock()


class NetworkRefused(OSError):
    pass


def _loopback(host) -> bool:
    if host in ("", "localhost"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _endpoint(family, kind, address) -> tuple:
    if family == _AF_UNIX:
        return (family, kind, address)
    host = "127.0.0.1" if address[0] in ("", "localhost") else address[0]
    return (family, kind, host, address[1])


def _check_connect(family, kind, address) -> None:
    with _lock:
        if _endpoint(family, kind, address) in _bound:
            return
        if family != _AF_UNIX and kind == socket.SOCK_STREAM:
            pair = (address[0], address[1])
            if pair in _registered or _resolved.get(pair) in _registered:
                return
    raise NetworkRefused(f"refused by the network guard: {address!r}")


def register(host: str, port: int) -> None:
    """Called for a connection the settings accepted. TCP only."""
    with _lock:
        _registered.add((host, port))


def unregister(host: str, port: int) -> None:
    with _lock:
        _registered.discard((host, port))


class _GuardedSocket(socket.socket):
    def connect(self, address):
        _check_connect(self.family, self.type, address)
        return super().connect(address)

    def connect_ex(self, address):
        _check_connect(self.family, self.type, address)
        return super().connect_ex(address)

    def bind(self, address):
        if self.family != _AF_UNIX and not _loopback(address[0]):
            raise NetworkRefused(f"bind refused by the network guard: {address!r}")
        super().bind(address)
        with _lock:
            _bound.add(_endpoint(self.family, self.type, self.getsockname()))

    def sendto(self, data, *args):
        _check_connect(self.family, self.type, args[-1])
        return super().sendto(data, *args)

    def sendmsg(self, buffers, ancdata=(), flags=0, address=None):
        if address is not None:
            _check_connect(self.family, self.type, address)
            return super().sendmsg(buffers, ancdata, flags, address)
        return super().sendmsg(buffers, ancdata, flags)


def _guarded_getaddrinfo(host, port, *args, **kwargs):
    name = host.decode() if isinstance(host, bytes) else host
    if name is None or _loopback(name):
        return _real["getaddrinfo"](host, port, *args, **kwargs)
    with _lock:
        known = isinstance(port, int) and (name, port) in _registered
    if not known:
        raise NetworkRefused(f"getaddrinfo refused by the network guard: {host!r}")
    found = _real["getaddrinfo"](host, port, *args, **kwargs)
    with _lock:
        for *_, address in found:
            _resolved[(address[0], address[1])] = (name, port)
    return found


def _loopback_only(name):
    real = _real[name]

    def guarded(host, *args, **kwargs):
        target = host[0] if isinstance(host, tuple) else host
        if not _loopback(target):
            raise NetworkRefused(f"{name} refused by the network guard: {host!r}")
        return real(host, *args, **kwargs)
    return guarded


def install_network_guard() -> None:
    socket.socket = _GuardedSocket                       # type: ignore[misc]
    socket.getaddrinfo = _guarded_getaddrinfo
    for name in _real:
        if name != "getaddrinfo":
            setattr(socket, name, _loopback_only(name))


def guard_installed() -> bool:
    return socket.socket is _GuardedSocket
```

- `register` is called by the model adapter after a connection was accepted, `unregister` when it is
  replaced. Nothing else calls them. A parser child registers nothing.
- Replace the class, not `socket.socket` with a function: `import ssl` fails otherwise.
- `spawn` runs the entry script again in each child, so the guard is there before the child's own code;
  the target installs it once more for a child started another way.
- `multiprocessing.Manager` and `Listener` connect to sockets of another process and are refused. The
  app uses pipes.
- Native code and `_socket` are not covered (rule §5, README).

## 8. The build

PyInstaller, in `installer/<app>.spec`:

```python
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

binaries += collect_dynamic_libs("sqlite_vec", search_patterns=["vec0.*"])
datas += collect_data_files("kiwipiepy_model")
datas += collect_data_files("rapidocr")
datas += [("../models", "<app>/resources/models")]
hiddenimports += ["kiwipiepy_model"]
```

- Without `search_patterns` the Linux build misses `vec0.so`.
- `python-hwpx`, `rhwp-python`, `pypdfium2`, `pdfplumber`, `python-docx`, `openpyxl`, `python-pptx`, `lxml`, `watchdog`
  and `onnxruntime` needed no line of their own.
- Expect several hundred megabytes: OpenCV, ONNX Runtime and the Korean language model are most of it.

`README.md` states: which formats are read; where the index is, that it holds the documents' text, and how to
delete it; what is sent where for each sending scope; that a document made to attack a parser is contained by a
PC with no network, not by the app; and that answers can be wrong and the source is to be read.

Container image: `uv sync --locked --no-dev` installs everything; copy `models/` in, and do not copy
`rag_eval/` or `tests/`.

## 9. Self-check additions (rule §5)

In the archetype's `--self-check` (or smoke test), in its temporary directory:

1. Connect to `192.0.2.1`; fail unless the guard refuses. The same inside one child.
2. Create a `vec0` table of dimension 3, insert one vector, find it. Fail if `VecStatus.error` is set.
3. Analyse "예산을 집행했다"; fail unless the result contains "예산". Store it, and find it through
   both keyword indexes (the second with "집행했").
4. Check the hashes of the shipped models, then read one small picture from `resources/` that holds a known
   Korean word.
5. Parse one tiny file of each supported format in a child; each holds a known word.

## 10. Tests and CI

- `addopts` gets `--disable-socket -m "not live"` in `pc-app-python`; web archetypes use the setting in
  `module-ai-api.md` §6.
- `children.py`: targets that hang, exit, send too much and take too much memory; an argument that cannot be
  pickled raises its own error.
- `netguard.py`: refused — an outside address, a loopback port another process opened, the same port on
  `127.0.0.2`, UDP, a name lookup, a bind to `0.0.0.0`. Allowed — a registered pair, `socketpair`, `ssl`,
  `asyncio`, a port this process bound. After `unregister`, refused again.
- `words_kiwi.py`: "예산" finds "예산을"; a word holding `"` or `OR` is only text.
- `nearest`: with most rows under a label the person lacks, `k` permitted rows still come back.
- CI caches uv's downloads as the archetype does. The shipped models are fetched by `scripts/fetch_models.py`
  in the job that builds, checked by hash.

## 11. Start of the project (S0)

Steps 1 and 2 come before the plan is written, because the answers decide its tasks; the orchestrator asks. Steps 3
and 4 come before the first line of search code:

1. Ask whether answer quality is to be measured, with the explanation in skill `rag-eval` §7, and write
   `Evaluation: yes` or `Evaluation: none` into `DECISIONS.md`. On `none`: `rag_eval/` and its documents are not
   made; what rule §4 states is built as stated; the chosen advanced techniques are built, and on once
   their tests pass; agentic search runs only when the user switches it on; training is not started;
   `README.md` and the app's information screen say that answer quality was not measured. Measuring can
   start at any later time.
2. Ask which advanced techniques the app gets, in the human's language, and write `Advanced: all` or the chosen names
   into `DECISIONS.md`:

   ```
   Basic search is always built: search by word and by meaning (hybrid search), ranking (reranking),
   answers with sources.
   Which of these shall be added? They are built after the basic search, one after another.

   1. Contextual Retrieval, RAPTOR: a short note on every passage so that it is found more easily, and
      summaries for questions about a whole subject
   2. OCR, layout analysis: reads scanned documents and pages in columns
   3. Vision model descriptions: puts pictures and charts into words so that they can be found
   4. Knowledge graph, GraphRAG: questions about how people, projects and rules are connected
   5. Table query: totals and statistics from tables, calculated by code
   6. CAG (whole document): reads one chosen document from start to end instead of pieces of it
   7. Agentic search: for hard questions the AI searches several times by itself
   8. SPLADE, ColBERT, ColPali: further search methods that find what the basic one misses
   9. Code search (syntax tree): finds functions and who calls them; only when the app is meant for it

   Extras. A does not include them; name their numbers if you want them:
   10. CRAG web search: when the documents do not hold the answer, searches the internet. Your question is
       sent outside; you see it and confirm each time
   11. Docling: a tool that reads many file formats. Good at tables and layout, but makes the app much larger, and
       does not read HWP. It can also be used only while building, to compare with
   12. RAGAS: a tool that scores answers during development. Not part of the finished app
   13. Replicas, partitions, sharding: spreads a server app over several machines for very many documents or users
   14. KV cache on disk: with number 6, a long document is not read again after the model app was closed. The
       contents of the document then stay on the disk until it is deleted

   A. All of 1 to 9 that fit this app (recommended). Building takes longer. On a PC without a graphics card some
      are slow, so the app shows the expected time first, and each can be switched off.
   B. Only some of them. You can answer with the numbers alone, for example "1, 2, 5".
   C. Basic search first. Any of them can be added later.
   ```

   Numbers alone mean B. B without numbers: ask once more, only for the numbers. "All except 8" is understood too.
   Every S7 and S10 technique of rule §4.14 belongs to a number: late chunking to 1; a document-reading model to 2;
   community summaries and graph query to 4; the others stand in the list by name.
   Show 10 only when `PRD.md` lets questions leave, 12 only with `Evaluation: yes`, 13 only for a server app, 14 only together with 6; keep the numbers.
   "A and 12" is a valid answer. An extra is adopted by its ADR (skill `adr`).
   Repeat in one line, before writing it down, what is built and what is not. With A, name whatever `PRD.md` has no
   use for (code search in an app without source code) and write it as `Advanced: all except <names>`.
   Scanned documents named in `PRD.md` always add number 2. Parent and child passages and the check of
   passage quality (S7) are part of the basic search. A technique not chosen keeps its port.
   Training a model (RAFT, Self-RAG, Search-R1; stage S13) is not on this list: it needs evaluation results first.
3. Copy this table into `DECISIONS.md`, whatever the answers were. Fill in "The project's" now, or at the stage in the
   last column, before code of that stage uses it.
4. Write `config.py` from it, and the test of rule §6 that compares the two.

| Setting | Start | Tuned at |
|---|---|---|
| Vector quantisation | None | S4 |
| Metadata weights per question kind | None | S5 |
| Longest chunk; overlap | 512 tokens; none | S2 |
| Similarity of versions | 0.9 | S2 |
| Candidates, keyword and vector | 50 each | S5 |
| Fusion constant | 60 | S5 |
| Passages after reranking | 8 | S6 |
| Share of the model's context for passages | Half | S9 |
| Longest wait for the model to read them; first budget before a speed is known | 60 seconds; 2,000 tokens | S9, S11 |
| Answer models with agentic search on by default | None | S10 |
| Shared content words in the claim check | 0.3 | S9 |
| Rounds, correction loop and agentic search | 3 | S9, S10 |
| Characters under which a PDF page is scanned | 30 | S10 |
| Quiet time before a file is read; full comparison | 2 seconds; at start and daily | S11 |
| Question records kept | 30 days | `PRD.md` |
| Runs per question | 3 | S0 |
| Largest file; archive files, size, depth | The project's | S1 |
| Parser child: time, output, resident memory, polling interval | The project's | S1 |
| Disk reserve; hardware profile | The project's | S11 |
| Condition for a new default; pass marks | The project's, before the run | S0 |

"Tuned at" is where an evaluation may change the value. Without evaluation the start value stays. With a graphics card or on a
server, candidate counts, token budget and rounds are tuned again. `PRD.md` or the
human can set any of them at any time.
