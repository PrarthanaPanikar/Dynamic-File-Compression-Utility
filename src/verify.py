import json
import pathlib
from src.decompress import decompress
from src.compress import sha256_file

def verify(manifest_path: str, dict_path: str | None = None) -> bool:
    """
    Parses a compression manifest file (.dfc.json), decompresses the output,
    and checks if the round-trip SHA-256 hash matches the original file.
    Deletes the temporary verification file upon completion.
    """
    man_p = pathlib.Path(manifest_path)
    if not man_p.exists():
        raise FileNotFoundError(f"Manifest file {manifest_path} not found")

    try:
        man = json.loads(man_p.read_text())
    except Exception as e:
        raise ValueError(f"Error parsing manifest JSON: {e}")

    orig_sha = man.get("sha256")
    comp_file = man.get("output")
    
    if not orig_sha or not comp_file:
        raise ValueError("Manifest is missing required integrity metadata")

    comp_p = pathlib.Path(comp_file)
    if not comp_p.exists():
        # Fallback: check relative to manifest folder
        comp_p = man_p.parent / pathlib.Path(comp_file).name
        if not comp_p.exists():
            raise FileNotFoundError(f"Compressed file {comp_file} not found")

    # Define a temporary path for verification
    tmp_verify_path = str(comp_p) + ".verify.tmp"
    
    try:
        # Perform decompression
        decompress(str(comp_p), tmp_verify_path, dict_path=dict_path)
        
        # Calculate SHA-256 of decompressed output
        decomp_sha = sha256_file(tmp_verify_path)
        
        # Verify hashes
        return decomp_sha == orig_sha
    finally:
        # Clean up temporary file
        tmp_p = pathlib.Path(tmp_verify_path)
        if tmp_p.exists():
            try:
                tmp_p.unlink()
            except Exception:
                pass
