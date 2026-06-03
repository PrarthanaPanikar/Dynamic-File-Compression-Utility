import mimetypes
import math
from collections import Counter
import pathlib

# Common magic bytes for compressed, media, and archive files
MAGIC = {
    b"\x1F\x8B": "gzip",
    b"\x42\x5A\x68": "bz2",
    b"\xFD\x37\x7A\x58\x5A\x00": "xz",
    b"\x28\xB5\x2F\xFD": "zstd",
    b"\xFF\xD8\xFF": "jpeg",
    b"\x89PNG\r\n\x1a\n": "png",
    b"HUFF": "huffman",
    b"PK\x03\x04": "zip",
}

def magic_type(path: str) -> str | None:
    """
    Reads the first 16 bytes of a file to check for known magic headers.
    """
    try:
        with open(path, "rb") as f:
            head = f.read(16)
        for m, t in MAGIC.items():
            if head.startswith(m):
                return t
    except Exception:
        pass
    return None

def sample_stats(path: str, n: int = 256 * 1024) -> dict:
    """
    Reads up to n bytes from the file to calculate entropy and text ratio.
    - Shannon Entropy ranges from 0 (completely repetitive) to 8 (fully random/compressed).
    - Text Ratio determines what proportion of the file looks like printable text.
    """
    try:
        with open(path, "rb") as f:
            buf = f.read(n)
    except Exception:
        return {"entropy": 0.0, "text_ratio": 0.0, "newlines": 0}

    if not buf:
        return {"entropy": 0.0, "text_ratio": 0.0, "newlines": 0}

    # Calculate Shannon Entropy
    total = len(buf)
    counter = Counter(buf)
    entropy = -sum((count / total) * math.log2(count / total) for count in counter.values())

    # Calculate Text Ratio (ASCII printable codes + basic controls: Tab, LF, CR)
    printable_chars = sum(1 for b in buf if (32 <= b <= 126) or b in (9, 10, 13))
    text_ratio = printable_chars / total

    # Count newline occurrences
    newlines = buf.count(b"\n")

    return {
        "entropy": entropy,
        "text_ratio": text_ratio,
        "newlines": newlines
    }

def guess_mime(path: str) -> str:
    """
    Guesses the MIME type based on file extension.
    """
    mt, _ = mimetypes.guess_type(path)
    return mt or "application/octet-stream"
