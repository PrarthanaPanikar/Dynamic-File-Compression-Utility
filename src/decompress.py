import gzip
import bz2
import lzma
import pathlib

try:
    import brotli  # type: ignore
except ImportError:
    brotli = None

try:
    import zstandard as zstd  # type: ignore
except ImportError:
    zstd = None

from src.huffman import decompress_bytes

def decompress(src: str, dst: str | None = None, dict_path: str | None = None) -> str:
    """
    Decompresses a compressed file (.zst, .br, .gz, .bz2, .xz, .huff, .store).
    Returns the absolute path of the decompressed output file.
    """
    src_path = pathlib.Path(src)
    if not src_path.exists():
        raise FileNotFoundError(f"Compressed file {src} not found")

    # Determine default destination if not provided
    if dst is None:
        # Strip extension if it matches our standard compression outputs
        for ext in (".zst", ".br", ".gz", ".bz2", ".xz", ".huff", ".store"):
            if src.endswith(ext):
                dst = src[:-len(ext)]
                break
        else:
            dst = src + ".decompressed"

    # Setup Zstd dictionary if provided
    dict_bytes = None
    if dict_path and src.endswith(".zst"):
        dict_p = pathlib.Path(dict_path)
        if dict_p.exists():
            dict_bytes = dict_p.read_bytes()

    # Decompress based on file suffix
    if src.endswith(".store"):
        with open(src, "rb") as fi, open(dst, "wb") as fo:
            for chunk in iter(lambda: fi.read(1024 * 1024), b""):
                fo.write(chunk)

    elif src.endswith(".zst"):
        if zstd is None:
            raise ImportError(
                "The 'zstandard' library is not installed in your active Python environment. "
                "Please run: pip install zstandard"
            )
        if dict_bytes:
            dict_data = zstd.ZstdExtractionDict(dict_bytes)
            dctx = zstd.ZstdDecompressor(dict_data=dict_data)
        else:
            dctx = zstd.ZstdDecompressor()

        with open(src, "rb") as fi, open(dst, "wb") as fo:
            with dctx.stream_writer(fo) as zw:
                for chunk in iter(lambda: fi.read(1024 * 1024), b""):
                    zw.write(chunk)

    elif src.endswith(".br"):
        if brotli is None:
            raise ImportError(
                "The 'brotli' library is not installed in your active Python environment. "
                "Please run: pip install brotli"
            )
        # Brotli decompression
        with open(src, "rb") as fi, open(dst, "wb") as fo:
            compressed_data = fi.read()
            fo.write(brotli.decompress(compressed_data))

    elif src.endswith(".gz"):
        with gzip.open(src, "rb") as fi, open(dst, "wb") as fo:
            for chunk in iter(lambda: fi.read(1024 * 1024), b""):
                fo.write(chunk)

    elif src.endswith(".bz2"):
        with bz2.open(src, "rb") as fi, open(dst, "wb") as fo:
            for chunk in iter(lambda: fi.read(1024 * 1024), b""):
                fo.write(chunk)

    elif src.endswith(".xz"):
        with lzma.open(src, "rb") as fi, open(dst, "wb") as fo:
            for chunk in iter(lambda: fi.read(1024 * 1024), b""):
                fo.write(chunk)

    elif src.endswith(".huff"):
        compressed_data = src_path.read_bytes()
        decompressed_data = decompress_bytes(compressed_data)
        with open(dst, "wb") as fo:
            fo.write(decompressed_data)

    else:
        raise ValueError(f"Unknown extension for decompression: {src}")

    return str(pathlib.Path(dst).resolve())
