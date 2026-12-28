"""One file per isolated interpreter. Read bytes on stdin, return inert JSON only."""

import codecs
import json
import logging
import resource
import sys
import zipfile
from io import BytesIO

import pypdf.filters  # noqa: F401 - lazy import must precede seccomp
import pyseccomp as seccomp
from defusedxml.ElementTree import fromstring
from pypdf import PdfReader

MAX_TEXT = 1_000_000
MAX_BLOCKS = 10000
WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class Rejected(Exception):
    pass


def restrict():
    # Warm up Python's lazy codec imports before blocking all filesystem access.
    for encoding in (
        "utf-8-sig",
        "utf-16-be",
        "utf-16-le",
        "charmap",
        "cp437",
        "cp1251",
        "latin1",
        "utf-16",
        "cp1252",
    ):
        codecs.lookup(encoding)
    fromstring(b"<test/>")
    resource.setrlimit(resource.RLIMIT_AS, (384 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    policy = seccomp.SyscallFilter(defaction=seccomp.ERRNO(1))
    for syscall in (
        "read write close exit exit_group brk mmap mprotect madvise mremap munmap "
        "futex rt_sigreturn rt_sigaction rt_sigprocmask clock_gettime getrandom "
        "getpid gettid fstat lseek ioctl sched_yield"
    ).split():
        if seccomp.resolve_syscall(seccomp.Arch.NATIVE, syscall) >= 0:
            policy.add_rule(seccomp.ALLOW, syscall)
    policy.load()


def paragraphs(data):
    if not data.startswith(b"PK\x03\x04"):
        raise Rejected("invalid")
    with zipfile.ZipFile(BytesIO(data)) as archive:
        files = archive.infolist()
        names = set(archive.namelist())
        if len(files) > 512 or sum(f.file_size for f in files) > 32 << 20:
            raise Rejected("limit")
        if (
            len(names) != len(files)
            or not {"[Content_Types].xml", "word/document.xml", "_rels/.rels"} <= names
        ):
            raise Rejected("invalid")
        for item in files:
            name = item.filename.lower()
            if (
                item.flag_bits & 1
                or name.endswith((".bin", ".exe"))
                or "embeddings/" in name
                or item.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
            ):
                raise Rejected("restricted")
            if not name.endswith((".xml", ".rels")):
                continue
            root = fromstring(archive.read(item), forbid_dtd=True)
            if name.endswith(".rels") and any(
                elem.get("TargetMode", "").lower() == "external" or ":" in elem.get("Target", "")
                for elem in root
            ):
                raise Rejected("restricted")
            if name == "[content_types].xml":
                types = [elem.get("ContentType", "") for elem in root]
                if any("macro" in t.lower() for t in types):
                    raise Rejected("restricted")
                if (
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
                    not in types
                ):
                    raise Rejected("invalid")
            if item.filename == "word/document.xml":
                document = root
        if document.tag != WORD + "document" or document.find(WORD + "body") is None:
            raise Rejected("invalid")
        for i, para in enumerate(document.iter(WORD + "p"), 1):
            parts = []
            for node in para.iter():
                if node.tag == WORD + "t":
                    parts.append(node.text or "")
                elif node.tag in (WORD + "br", WORD + "tab"):
                    parts.append(" ")
            yield f"Абзац {i}", "".join(parts)


def pages(data):
    if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-1024:]:
        raise Rejected("invalid")
    reader = PdfReader(BytesIO(data), strict=True)
    if reader.is_encrypted:
        raise Rejected("restricted")
    root = reader.root_object
    if any(key in root for key in ("/OpenAction", "/AA", "/AcroForm", "/Collection")):
        raise Rejected("restricted")
    names = root.get("/Names")
    if names and any(key in names.get_object() for key in ("/JavaScript", "/EmbeddedFiles")):
        raise Rejected("restricted")
    if len(reader.pages) > 200:
        raise Rejected("limit")
    if not len(reader.pages):
        raise Rejected("invalid")
    for i, page in enumerate(reader.pages, 1):
        if "/AA" in page:
            raise Rejected("restricted")
        for annotation in page.get("/Annots", []).get_object() if "/Annots" in page else []:
            obj = annotation.get_object()
            if obj.get("/Subtype") != "/Link" or "/AA" in obj or "/A" in obj:
                raise Rejected("restricted")
        yield f"Страница {i}", page.extract_text()


def lines(data):
    text = data.decode("utf-8-sig")
    if any(ord(c) < 32 and c not in "\r\n\t" for c in text):
        raise Rejected("invalid")
    for i, line in enumerate(text.splitlines(), 1):
        yield f"Строка {i}", line


def extract(kind, data):
    blocks = []
    length = 0
    partial = False
    for locator, text in {"txt": lines, "docx": paragraphs, "pdf": pages}[kind](data):
        text = text.replace("\x00", "\ufffd").strip()
        length += len(text)
        if length > MAX_TEXT or len(blocks) >= MAX_BLOCKS:
            raise Rejected("limit")
        if text or kind == "pdf":
            blocks.append((locator, text))
        if not text and kind == "pdf":
            partial = True
    if not blocks and kind == "txt":
        raise Rejected("invalid")
    return {"blocks": blocks, "error": "empty" if partial or not blocks else ""}


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    restrict()
    try:
        result = extract(sys.argv[1], sys.stdin.buffer.read())
    except Rejected as exc:
        result = {"error": str(exc)}
    except (MemoryError, RecursionError):
        result = {"error": "limit"}
    except (ImportError, PermissionError):
        result = {"error": "unavailable"}
    except Exception:
        result = {"error": "invalid"}
    sys.stdout.buffer.write(
        json.dumps(result, ensure_ascii=False).encode("utf-8", errors="replace")
    )
