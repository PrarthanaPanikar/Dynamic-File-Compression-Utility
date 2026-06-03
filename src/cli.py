import argparse
import pathlib
import sys
import time
import os

from src.compress import compress_file, sha256_file
from src.decompress import decompress
from src.verify import verify
from src.dict_train import train_dict
from src.archive import compress_folder, decompress_folder

def run_benchmark(path: str):
    """
    Runs a performance benchmark by compressing the target file with all codecs.
    Measures compression speed, decompression speed, size reduction, and verifies integrity.
    """
    p = pathlib.Path(path)
    if not p.exists() or not p.is_file():
        print(f"Error: Target '{path}' must be an existing file to run a benchmark.")
        return

    orig_size = p.stat().st_size
    if orig_size == 0:
        print("Error: Cannot benchmark an empty file.")
        return

    orig_sha = sha256_file(path)
    print(f"\n=======================================================")
    print(f"  BENCHMARKING COMPRESSION CODECS FOR:")
    print(f"  File: {p.name}")
    print(f"  Original Size: {orig_size:,} bytes")
    print(f"=======================================================")
    print(f"{'Codec':<12} | {'Out Size (B)':<12} | {'Ratio':<6} | {'Comp (s)':<8} | {'Decomp (s)':<10} | {'Integrity':<8}")
    print(f"-" * 70)

    # We will test each codec at balanced level
    configs = [
        ("store", "store", 0),
        ("huffman", "huffman", 0),
        ("zstd (lvl 3)", "zstd", 3),
        ("zstd (lvl 7)", "zstd", 7),
        ("brotli (lvl 6)", "brotli", 6),
        ("gzip (lvl 6)", "gzip", 6),
        ("bzip2 (lvl 6)", "bz2", 6),
        ("lzma (lvl 6)", "lzma", 6),
    ]

    for label, codec, level in configs:
        # Override choosing logic to force strategy
        from src.strategy import Plan
        import src.compress as c_module
        
        # We temporarily mock choose_strategy inside compress to return our custom plan
        original_chooser = c_module.choose_strategy
        is_store = (codec == "store")
        c_module.choose_strategy = lambda *args, **kwargs: Plan(
            codec=codec, level=level, chunk=1024 * 1024, threads=0, store=is_store
        )
        
        tmp_out = f"benchmark_tmp{label.replace(' ', '_').replace('(', '').replace(')', '')}"
        # Determine appropriate extension from standard map
        ext_map = {
            "store": ".store",
            "zstd": ".zst",
            "brotli": ".br",
            "gzip": ".gz",
            "bz2": ".bz2",
            "lzma": ".xz",
            "huffman": ".huff"
        }
        ext = ext_map.get(codec, ".compressed")
        tmp_compressed = tmp_out + ext
        tmp_decompressed = tmp_out + ".decomp"

        try:
            # 1. Measure compression
            t0 = time.time()
            man = compress_file(path, dst=tmp_compressed)
            comp_time = time.time() - t0
            comp_size = pathlib.Path(tmp_compressed).stat().st_size

            # 2. Measure decompression
            t0 = time.time()
            decompress(tmp_compressed, dst=tmp_decompressed)
            decomp_time = time.time() - t0

            # 3. Check integrity
            decomp_sha = sha256_file(tmp_decompressed)
            integrity = "PASS" if decomp_sha == orig_sha else "FAIL"

            ratio = comp_size / orig_size
            print(f"{label:<12} | {comp_size:<12,} | {ratio:.3f} | {comp_time:<8.4f} | {decomp_time:<10.4f} | {integrity:<8}")

        except Exception as e:
            print(f"{label:<12} | {'FAILED':<12} | {'-':<6} | {'-':<8} | {'-':<10} | {str(e)[:8]:<8}")
        finally:
            # Restore strategy selector
            c_module.choose_strategy = original_chooser
            # Clean up temp files
            for fpath in (tmp_compressed, tmp_decompressed, tmp_compressed + ".dfc.json"):
                fp = pathlib.Path(fpath)
                if fp.exists():
                    try:
                        fp.unlink()
                    except Exception:
                        pass
    print(f"=======================================================\n")

def main():
    ap = argparse.ArgumentParser(
        prog="dfc",
        description="Dynamic File Compression Utility - Smart Multi-Codec Compression Pipeline"
    )
    sub = ap.add_subparsers(dest="cmd", help="Subcommands")

    # Compress Command
    c = sub.add_parser("compress", help="Compress a file or folder")
    c.add_argument("path", help="Path to the file or directory to compress")
    c.add_argument("--mode", choices=["auto", "fast", "balanced", "max", "huffman"], default="auto",
                   help="Compression mode strategy (default: auto)")
    c.add_argument("--out", help="Explicit path for the compressed output file")
    c.add_argument("--dict", help="Path to a pre-trained compression dictionary (zstd only)")

    # Decompress Command
    d = sub.add_parser("decompress", help="Decompress a file or folder archive")
    d.add_argument("path", help="Path to the compressed file (.zst, .br, .gz, .bz2, .xz, .huff, .store, .tar.zst)")
    d.add_argument("--out", help="Path for the decompressed file or output folder")
    d.add_argument("--dict", help="Path to a compression dictionary (zstd only)")

    # Verify Command
    v = sub.add_parser("verify", help="Verify compressed file integrity using its .dfc.json manifest")
    v.add_argument("manifest", help="Path to the .dfc.json manifest file")
    v.add_argument("--dict", help="Path to the compression dictionary (zstd only)")

    # Train Dictionary Command
    t = sub.add_parser("train-dict", help="Train a Zstandard compression dictionary from text sample files")
    t.add_argument("--glob", default="samples/*.log", help="Glob pattern to locate training text samples")
    t.add_argument("--size", type=int, default=112 * 1024, help="Size of the dictionary in bytes (default: 112 KB)")
    t.add_argument("--out-dir", default=".", help="Directory to save the trained dictionary file (default: current dir)")

    # Benchmark Command
    b = sub.add_parser("benchmark", help="Benchmark performance of all codecs on a file")
    b.add_argument("path", help="Path of the file to benchmark")

    args = ap.parse_args()

    if args.cmd == "compress":
        path_p = pathlib.Path(args.path)
        if not path_p.exists():
            print(f"Error: Path '{args.path}' does not exist.")
            sys.exit(1)

        t0 = time.time()
        if path_p.is_dir():
            # Directory compression
            if args.mode == "huffman":
                print("Error: Custom Huffman codec only supports single-file compression. For folders, use 'auto', 'fast' or 'max'.")
                sys.exit(1)
            print(f"Compressing directory '{args.path}' in archive mode...")
            dst = args.out
            if dst is None:
                dst = str(path_p.resolve()) + ".tar.zst"
            
            # Archive strategy: Zstd default level
            level = 8 if args.mode in ("auto", "balanced") else 3 if args.mode == "fast" else 15
            archive_path = compress_folder(args.path, dst=dst, level=level)
            print(f"Successfully archived & compressed folder: {archive_path}")
            print(f"Time taken: {time.time() - t0:.2f} seconds")
        else:
            # File compression
            print(f"Compressing file '{args.path}' in '{args.mode}' mode...")
            man = compress_file(args.path, dst=args.out, mode=args.mode, dict_path=args.dict)
            ratio = man["out_bytes"] / man["orig_bytes"] if man["orig_bytes"] > 0 else 0
            print(f"SUCCESS: {man['output']}")
            print(f"Codec: {man['codec']} (Level {man['level']})")
            print(f"Size: {man['orig_bytes']:,} B -> {man['out_bytes']:,} B (Ratio: {ratio:.3f})")
            print(f"Time: {man['time_seconds']:.4f} seconds")
            print(f"Manifest saved to: {man['output']}.dfc.json")

    elif args.cmd == "decompress":
        path_p = pathlib.Path(args.path)
        if not path_p.exists():
            print(f"Error: File '{args.path}' not found.")
            sys.exit(1)

        t0 = time.time()
        # Check if it's a tar.zst folder archive
        if args.path.endswith(".tar.zst"):
            dest_dir = args.out
            if dest_dir is None:
                dest_dir = str(path_p.resolve())[:-8] + "_extracted"
            print(f"Extracting folder archive '{args.path}' to directory '{dest_dir}'...")
            out_folder = decompress_folder(args.path, dest_dir)
            print(f"SUCCESS: Extracted to folder {out_folder}")
            print(f"Time: {time.time() - t0:.2f} seconds")
        else:
            # Standard file decompression
            print(f"Decompressing '{args.path}'...")
            out_file = decompress(args.path, dst=args.out, dict_path=args.dict)
            print(f"SUCCESS: Restored to file {out_file}")
            print(f"Time: {time.time() - t0:.2f} seconds")

    elif args.cmd == "verify":
        print(f"Verifying integrity manifest '{args.manifest}'...")
        try:
            ok = verify(args.manifest, dict_path=args.dict)
            if ok:
                print("INTEGRITY CHECK: [PASS] (SHA-256 matched, file matches original exactly)")
            else:
                print("INTEGRITY CHECK: [FAIL] (SHA-256 checksum mismatch!)")
                sys.exit(1)
        except Exception as e:
            print(f"INTEGRITY CHECK: [FAIL] ({e})")
            sys.exit(1)

    elif args.cmd == "train-dict":
        print(f"Training Zstd dictionary on samples matching '{args.glob}'...")
        try:
            dict_path = train_dict(args.glob, dict_size=args.size, out_dir=args.out_dir)
            print(f"SUCCESS: Zstandard compression dictionary saved!")
            print(f"Dictionary Path: {dict_path}")
        except Exception as e:
            print(f"Error: Dictionary training failed. {e}")
            sys.exit(1)

    elif args.cmd == "benchmark":
        run_benchmark(args.path)

    else:
        ap.print_help()

if __name__ == "__main__":
    main()
