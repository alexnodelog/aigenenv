---
name: rag-setup
description: Add document search to a project under module-rag — install and pin the parsers, kiwipiepy, sqlite-vec, RapidOCR and ONNX Runtime, fetch and check the shipped OCR and layout models, load sqlite-vec on each connection, build the Korean keyword index and the permission-filtered vector query, take pictures out of HWP files, run parsers in watched child processes, install the network guard, and put all of it into the PyInstaller build, --self-check and CI. Use when the first document-search task of a project starts (stage S0); when a parser, kiwipiepy, sqlite-vec, rapidocr or onnxruntime is added or upgraded; when editing adapters/netguard.py, children.py, words_kiwi.py, ocr_onnx.py or the document-search lines of installer/<app>.spec; or when the built app fails with "vec0" "cannot open shared object file", cannot find kiwipiepy_model or a RapidOCR file, or tries to download a model.
---

# rag-setup

Procedures for `rules/module-rag.md` §2, §3, §4.1, §4.2, §4.4, §4.6 and §5. The rules stay
there; this file says how. The general build, packaging and CI procedures are in
`pyside-release`, `python-web-release` and `web-api-release`. Pin every version exactly in the
project; this file names none.

The code below was run on Linux with Python 3.12. On another OS the self-check (§9) is what
shows that it works.

## 1. Add the dependencies

Adding a dependency is approved by the human first (`GLOBAL_RULES.md` §4). Add only what the
current stage needs:

| Stage | Command |
|---|---|
| S0, PC | `uv add "sqlite-vec==<version>" "kiwipiepy==<version>" "pypdfium2==<version>" "python-docx==<version>" "psutil==<version>"` |
| S0, server | The same, adding `"pgvector==<version>"`. `sqlite-vec` stays: development and tests use SQLite |
| S1 | `uv add "syhwp==<version>" "olefile==<version>" "pdfplumber==<version>" "openpyxl==<version>" "python-pptx==<version>" "lxml==<version>"` |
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
   (`PP-DocLayout…_onnx`). A copy under another account is not used.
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
and orientation models come inside the `rapidocr` package.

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

## 5. Pictures inside HWP files (rule §4.2)

`syhwp` marks where a picture is but does not return it, and misses some inside tables. This reads
them all from the file:

```python
import io
import zipfile
import zlib

import olefile


def hwp_pictures(data: bytes, max_bytes: int) -> list[tuple[str, bytes]]:
    """The pictures stored in an HWP 5 or HWPX file, in the order the file lists them."""
    if olefile.isOleFile(data):
        return _from_hwp(data, max_bytes)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        found = []
        for name in archive.namelist():
            if name.startswith("BinData/") and not name.endswith("/"):
                with archive.open(name) as part:
                    found.append((name, _limited(part.read(max_bytes + 1), max_bytes)))
        return found


def _from_hwp(data: bytes, max_bytes: int) -> list[tuple[str, bytes]]:
    found = []
    with olefile.OleFileIO(io.BytesIO(data)) as ole:
        for path in ole.listdir():
            if path[0] != "BinData":
                continue
            raw = ole.openstream(path).read(max_bytes + 1)
            try:  # stored as raw deflate unless the document says otherwise
                raw = zlib.decompressobj(-15).decompress(raw, max_bytes + 1)
            except zlib.error:
                pass
            found.append((path[-1], _limited(raw, max_bytes)))
    return found


def _limited(raw: bytes, max_bytes: int) -> bytes:
    if len(raw) > max_bytes:
        raise ValueError(f"picture over {max_bytes} bytes")
    return raw
```

The order here is the order of storage, not of appearance. Unless the parser gives a link between
the two, the position is "picture n of the document". Formats that Pillow cannot open (`OLE`, `WMF`,
`EMF`) are listed in the document's status as not read.

`syhwp.open` takes a path only: inside the parser child, write the bytes to a file in the temporary
folder the app passes, and delete it in `finally`.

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
- `syhwp`, `olefile`, `pypdfium2`, `pdfplumber`, `python-docx`, `openpyxl`, `python-pptx`, `lxml`, `watchdog`
  and `onnxruntime` needed no line of their own.
- Expect several hundred megabytes: OpenCV, ONNX Runtime and the Korean language model are most of it.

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
