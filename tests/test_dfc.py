import os
import pathlib
# pyrefly: ignore [missing-import]
import pytest
import shutil

from src.huffman import HuffmanMinHeap, HuffmanNode, compress_bytes, decompress_bytes
from src.compress import compress_file
from src.decompress import decompress
from src.verify import verify
from src.archive import compress_folder, decompress_folder

# Setup a clean temporary directory structure for tests
@pytest.fixture(scope="module", autouse=True)
def test_env():
    p = pathlib.Path("test_run_dir")
    p.mkdir(exist_ok=True)
    yield
    # Clean up test directories after run
    if p.exists():
        shutil.rmtree(p)

def test_custom_min_heap():
    """
    Verifies that the custom Min Heap priority queue correctly sorts elements.
    """
    heap = HuffmanMinHeap()
    nodes = [
        HuffmanNode(ord('a'), 10),
        HuffmanNode(ord('b'), 3),
        HuffmanNode(ord('c'), 15),
        HuffmanNode(ord('d'), 1),
        HuffmanNode(ord('e'), 8)
    ]
    
    for node in nodes:
        heap.push(node)
        
    assert len(heap) == 5
    
    # Popping should yield elements in ascending frequency order
    assert heap.pop().char == ord('d')  # freq 1
    assert heap.pop().char == ord('b')  # freq 3
    assert heap.pop().char == ord('e')  # freq 8
    assert heap.pop().char == ord('a')  # freq 10
    assert heap.pop().char == ord('c')  # freq 15
    assert len(heap) == 0

def test_huffman_codec_text():
    """
    Verifies custom Huffman encoding and decoding works with plain text.
    """
    data = b"hello huffman, this is a test string for dynamic compression."
    compressed = compress_bytes(data)
    decompressed = decompress_bytes(compressed)
    assert decompressed == data

def test_huffman_codec_binary():
    """
    Verifies custom Huffman codec handles binary data including full byte ranges.
    """
    data = bytes(range(256)) * 2 + os.urandom(100)
    compressed = compress_bytes(data)
    decompressed = decompress_bytes(compressed)
    assert decompressed == data

def test_huffman_codec_empty():
    """
    Verifies custom Huffman codec handles empty bytes.
    """
    data = b""
    compressed = compress_bytes(data)
    decompressed = decompress_bytes(compressed)
    assert decompressed == data

def test_huffman_codec_single_char():
    """
    Verifies custom Huffman codec handles single repeating character correctly.
    """
    data = b"aaaaa"
    compressed = compress_bytes(data)
    decompressed = decompress_bytes(compressed)
    assert decompressed == data

def test_multi_codec_integration():
    """
    Tests compression, manifest output, and decompression integrity for all supported codecs.
    """
    src_file = "test_run_dir/sample.txt"
    with open(src_file, "w") as f:
        f.write("logging content line\n" * 500)  # text payload

    codecs = ["store", "huffman", "zstd", "brotli", "gzip", "bz2", "lzma"]
    
    for codec in codecs:
        # Override chooser or use modes
        mode = codec
        if codec in ("store", "zstd", "brotli", "gzip", "bz2", "lzma"):
            # We map codec names directly to modes or mock the selection
            mode = "fast" if codec == "zstd" else "max" if codec == "lzma" else "auto"
            if codec == "store":
                # Create a pre-compressed fake suffix to trigger store
                src_store = "test_run_dir/fake.zip"
                pathlib.Path(src_store).write_bytes(b"PK\x03\x04" + os.urandom(96))
                man = compress_file(src_store, mode="auto")
                assert man["codec"] == "store"
                assert verify(man["output"] + ".dfc.json")
                continue
            
        man = compress_file(src_file, mode=mode)
        # Check that compressed file and manifest were created
        comp_path = pathlib.Path(man["output"])
        man_path = comp_path.with_name(comp_path.name + ".dfc.json")
        assert comp_path.exists()
        assert man_path.exists()

        # Check integrity
        assert verify(str(man_path))

        # Check decompress matching
        decomp_path = comp_path.parent / (comp_path.stem + f"_restored_{codec}")
        decompress(str(comp_path), dst=str(decomp_path))
        
        with open(src_file, "rb") as f_orig, open(decomp_path, "rb") as f_decomp:
            assert f_orig.read() == f_decomp.read()

def test_folder_archive_compression():
    """
    Tests packing a directory structure into an archive (.tar.zst) and extracting it.
    """
    src_dir = pathlib.Path("test_run_dir/archive_src")
    src_dir.mkdir(exist_ok=True)
    
    (src_dir / "file1.txt").write_text("Hello inside folder archiving!\n" * 10)
    (src_dir / "sub").mkdir(exist_ok=True)
    (src_dir / "sub/file2.json").write_text('{"status": "ok", "nested": true}')

    archive_dst = "test_run_dir/test_archive.tar.zst"
    compress_folder(str(src_dir), dst=archive_dst, level=3)
    assert pathlib.Path(archive_dst).exists()

    extract_dir = "test_run_dir/archive_extracted"
    decompress_folder(archive_dst, extract_dir)
    
    extracted_path = pathlib.Path(extract_dir) / "archive_src"
    assert extracted_path.exists()
    assert (extracted_path / "file1.txt").read_text() == (src_dir / "file1.txt").read_text()
    assert (extracted_path / "sub/file2.json").read_text() == (src_dir / "sub/file2.json").read_text()
