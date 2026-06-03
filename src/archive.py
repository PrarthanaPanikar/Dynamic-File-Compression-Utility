import tarfile
import pathlib

try:
    import zstandard as zstd  # type: ignore
except ImportError:
    zstd = None

def compress_folder(folder: str, dst: str | None = None, level: int = 8) -> str:
    """
    Packs a folder structure into an in-memory Tar stream and compresses it using Zstandard.
    Outputs a '.tar.zst' archive.
    """
    if zstd is None:
        raise ImportError(
            "The 'zstandard' library is not installed in your active Python environment. "
            "Please run: pip install zstandard"
        )
    folder_path = pathlib.Path(folder)
    if not folder_path.exists() or not folder_path.is_dir():
        raise ValueError(f"Source folder '{folder}' does not exist or is not a directory")

    if dst is None:
        dst = str(folder_path.resolve()) + ".tar.zst"

    cctx = zstd.ZstdCompressor(level=level)
    
    with open(dst, "wb") as fo:
        with cctx.stream_writer(fo) as zw:
            # Mode "w|" opens tarfile for writing as a stream (pipe)
            with tarfile.open(mode="w|", fileobj=zw) as tar:
                tar.add(str(folder_path), arcname=folder_path.name)

    return str(pathlib.Path(dst).resolve())

def decompress_folder(archive: str, dest_dir: str) -> str:
    """
    Decompresses a '.tar.zst' archive back to a folder.
    """
    if zstd is None:
        raise ImportError(
            "The 'zstandard' library is not installed in your active Python environment. "
            "Please run: pip install zstandard"
        )
    archive_path = pathlib.Path(archive)
    if not archive_path.exists():
        raise FileNotFoundError(f"Archive file '{archive}' not found")

    dest_path = pathlib.Path(dest_dir)
    dest_path.mkdir(parents=True, exist_ok=True)

    dctx = zstd.ZstdDecompressor()
    
    with open(archive, "rb") as fi:
        with dctx.stream_reader(fi) as zr:
            # Mode "r|" opens tarfile for reading as a stream (pipe)
            with tarfile.open(mode="r|", fileobj=zr) as tar:
                tar.extractall(path=str(dest_path))

    return str(dest_path.resolve())
