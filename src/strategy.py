from dataclasses import dataclass
from src.detector import magic_type, sample_stats, guess_mime

@dataclass
class Plan:
    codec: str
    level: int
    chunk: int
    threads: int
    store: bool = False
    dict_id: str | None = None

def choose_strategy(path: str, mode: str = "auto") -> Plan:
    """
    Analyzes the file and chooses the optimal compression plan.
    Supported modes: 'auto', 'fast', 'balanced', 'max', 'huffman'
    """
    # 1. Check if already compressed by checking magic bytes
    mt = magic_type(path)
    if mt in {"gzip", "bz2", "xz", "zstd", "zip", "jpeg", "png", "huffman"}:
        return Plan(codec="store", level=0, chunk=0, threads=0, store=True)

    # 2. Get file mime and statistics
    mime = guess_mime(path)
    stats = sample_stats(path)
    
    # Heuristics
    is_text = stats["text_ratio"] > 0.75 and stats["entropy"] < 7.7
    is_highly_compressible = stats["entropy"] < 4.0
    
    # 3. Mode overrides
    if mode == "huffman":
        return Plan(codec="huffman", level=0, chunk=1024 * 1024, threads=0)
    elif mode == "fast":
        # Fast compression: light Zstd configuration
        return Plan(codec="zstd", level=3, chunk=1024 * 1024, threads=0)
    elif mode == "max":
        # Max compression: heavy LZMA configuration
        return Plan(codec="lzma", level=7, chunk=1024 * 1024, threads=0)
    elif mode == "balanced":
        # Balanced: intermediate Zstd configuration
        return Plan(codec="zstd", level=6, chunk=2 * 1024 * 1024, threads=0)

    # 4. 'auto' mode selection logic
    # Avoid compressing image, video, and audio assets, or already compressed archives
    if (mime.startswith("image/") or 
        mime.startswith("video/") or 
        mime.startswith("audio/") or
        mime in {"application/zip", "application/x-zip-compressed", "application/x-tar", "application/gzip", "application/x-7z-compressed"}):
        return Plan(codec="store", level=0, chunk=0, threads=0, store=True)

    # Web text assets do very well with Brotli
    if mime in {"text/html", "text/css", "application/javascript"} or (is_text and "html" in mime):
        return Plan(codec="brotli", level=6, chunk=1024 * 1024, threads=0)
        
    # Generic text, CSVs, JSONs, or highly repetitive data do well with Zstd
    if is_text or mime in {"application/json", "text/csv", "text/plain"}:
        return Plan(codec="zstd", level=7, chunk=4 * 1024 * 1024, threads=0)

    # Default fallback: Zstd balanced
    return Plan(codec="zstd", level=6, chunk=2 * 1024 * 1024, threads=0)
