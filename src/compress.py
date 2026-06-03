import gzip
import bz2
import lzma
import os
import hashlib
import json
import time
import pathlib
try:
    import brotli  # type: ignore
except ImportError:
    brotli = None

try:
    import zstandard as zstd  # type: ignore
except ImportError:
    zstd = None

from src.strategy import choose_strategy, Plan
from src.huffman import compress_bytes

def sha256_file(path: str) -> str:
    """
    Computes SHA-256 hash of a file in a streaming (memory-safe) manner.
    """
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
    except Exception as e:
        raise IOError(f"Error computing hash for {path}: {e}")
    return h.hexdigest()

def compress_file(src: str, dst: str | None = None, mode: str = "auto", dict_path: str | None = None) -> dict:
    """
    Compresses a file using the strategy decided by the auto-selection engine or forced mode.
    Writes a companion metadata manifest (.dfc.json) on completion.
    """
    src_path = pathlib.Path(src)
    if not src_path.exists():
        raise FileNotFoundError(f"Source file {src} not found")

    # Determine strategy
    plan = choose_strategy(src, mode)
    
    # Track dictionary ID if loading a pre-trained dictionary
    dict_bytes = None
    dict_id = None
    if dict_path and plan.codec == "zstd":
        dict_p = pathlib.Path(dict_path)
        if dict_p.exists():
            dict_bytes = dict_p.read_bytes()
            dict_id = dict_p.stem
            plan.dict_id = dict_id

    # Determine output extension
    ext_map = {
        "store": ".store",
        "zstd": ".zst",
        "brotli": ".br",
        "gzip": ".gz",
        "bz2": ".bz2",
        "lzma": ".xz",
        "huffman": ".huff"
    }
    
    suffix = ext_map.get(plan.codec, ".compressed")
    if dst is None:
        dst = str(src_path) + suffix

    t0 = time.time()

    # 1. Zero-compression Store mode
    if plan.store:
        with open(src, "rb") as fi, open(dst, "wb") as fo:
            for chunk in iter(lambda: fi.read(1024 * 1024), b""):
                fo.write(chunk)

    # 2. Zstandard Codec
    elif plan.codec == "zstd":
        if zstd is None:
            raise ImportError(
                "The 'zstandard' library is not installed in your active Python environment. "
                "Please run: pip install zstandard"
            )
        if dict_bytes:
            dict_data = zstd.ZstdCompressionDict(dict_bytes)
            cctx = zstd.ZstdCompressor(level=plan.level, dict_data=dict_data)
        else:
            cctx = zstd.ZstdCompressor(level=plan.level, threads=plan.threads)

        with open(src, "rb") as fi, open(dst, "wb") as fo:
            with cctx.stream_writer(fo) as zw:
                for chunk in iter(lambda: fi.read(plan.chunk), b''):
                    zw.write(chunk)

    # 3. Brotli Codec
    elif plan.codec == "brotli":
        if brotli is None:
            raise ImportError(
                "The 'brotli' library is not installed in your active Python environment. "
                "Please run: pip install brotli"
            )
        enc = brotli.Compressor(quality=plan.level)
        with open(src, "rb") as fi, open(dst, "wb") as fo:
            for chunk in iter(lambda: fi.read(plan.chunk), b''):
                fo.write(enc.process(chunk))
            fo.write(enc.finish())

    # 4. Gzip Codec
    elif plan.codec == "gzip":
        with open(src, "rb") as fi, gzip.open(dst, "wb", compresslevel=plan.level) as fo:
            for chunk in iter(lambda: fi.read(plan.chunk), b""):
                fo.write(chunk)

    # 5. Bzip2 Codec
    elif plan.codec == "bz2":
        # bz2 accepts compression levels from 1 to 9
        lvl = min(9, max(1, plan.level))
        with open(src, "rb") as fi, bz2.open(dst, "wb", compresslevel=lvl) as fo:
            for chunk in iter(lambda: fi.read(plan.chunk), b""):
                fo.write(chunk)

    # 6. LZMA/XZ Codec
    elif plan.codec == "lzma":
        lvl = min(9, max(0, plan.level))
        with open(src, "rb") as fi, lzma.open(dst, "wb", preset=lvl) as fo:
            for chunk in iter(lambda: fi.read(plan.chunk), b""):
                fo.write(chunk)

    # 7. Algorithmic Huffman Codec (DSA Engine)
    elif plan.codec == "huffman":
        # Huffman coding requires single-pass file scanning to build frequencies,
        # so we read the entire file into memory here (appropriate for moderate course files).
        raw_bytes = src_path.read_bytes()
        compressed = compress_bytes(raw_bytes)
        with open(dst, "wb") as fo:
            fo.write(compressed)

    elapsed = time.time() - t0

    # Write Manifest File
    manifest_data = {
        "source": os.path.abspath(src),
        "output": os.path.abspath(dst),
        "codec": plan.codec,
        "level": plan.level,
        "chunk_size": plan.chunk,
        "dict_id": plan.dict_id,
        "sha256": sha256_file(src),
        "orig_bytes": src_path.stat().st_size,
        "out_bytes": pathlib.Path(dst).stat().st_size,
        "time_seconds": round(elapsed, 4),
    }

    manifest_path = dst + ".dfc.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest_data, f, indent=2)

    return manifest_data
