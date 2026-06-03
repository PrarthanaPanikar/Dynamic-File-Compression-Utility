import pathlib
import random

try:
    import zstandard as zstd  # type: ignore
except ImportError:
    zstd = None

def train_dict(glob_pattern: str = "samples/*.log", dict_size: int = 112 * 1024, out_dir: str = ".") -> str:
    """
    Finds files matching a glob pattern, samples small chunks from them,
    trains a Zstandard compression dictionary, and writes it to a file.
    Returns the file path of the saved dictionary.
    """
    if zstd is None:
        raise ImportError(
            "The 'zstandard' library is not installed in your active Python environment. "
            "Please run: pip install zstandard"
        )
    paths = list(pathlib.Path(".").glob(glob_pattern))
    if not paths:
        # Fallback to search recursively or absolute paths
        paths = list(pathlib.Path(glob_pattern).parent.glob(pathlib.Path(glob_pattern).name))
        
    if not paths:
        raise FileNotFoundError(f"No training samples found matching: {glob_pattern}")

    samples = []
    # Collect small 4KB sample blocks from files
    for p in paths:
        if p.is_file():
            try:
                b = p.read_bytes()
                if not b:
                    continue
                # If file is small, add the whole file as a sample
                if len(b) <= 4096:
                    samples.append(b)
                else:
                    # Take up to 50 random chunks of 4KB
                    num_samples = min(50, len(b) // 4096)
                    for _ in range(num_samples):
                        start_idx = random.randrange(0, len(b) - 4096)
                        samples.append(b[start_idx : start_idx + 4096])
            except Exception:
                continue

    if not samples:
        raise ValueError("Could not extract any valid non-empty samples for dictionary training")

    # Train dictionary using zstandard API
    dict_data = zstd.train_dictionary(dict_size, samples)
    
    # Save the trained dictionary
    dict_id = f"zstd_{dict_size}_{len(paths)}"
    out_path = pathlib.Path(out_dir) / f"{dict_id}.dict"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(dict_data.as_bytes())

    return str(out_path.resolve())
