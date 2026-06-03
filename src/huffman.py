class HuffmanNode:
    """
    Represents a node in the Huffman Tree.
    Contains support for comparison operations based on frequency
    and a unique sequence ID to guarantee stable heap tie-breaking.
    """
    _id_counter = 0

    def __init__(self, char: int | None, freq: int, left=None, right=None):
        self.char = char  # Byte value (0-255) or None for internal nodes
        self.freq = freq
        self.left = left
        self.right = right
        self.node_id = HuffmanNode._get_unique_id()

    @classmethod
    def _get_unique_id(cls):
        cls._id_counter += 1
        return cls._id_counter

    def __lt__(self, other: "HuffmanNode") -> bool:
        if self.freq != other.freq:
            return self.freq < other.freq
        # Stable sorting tie-breaker
        return self.node_id < other.node_id

    def __le__(self, other: "HuffmanNode") -> bool:
        if self.freq != other.freq:
            return self.freq <= other.freq
        return self.node_id <= other.node_id

    def is_leaf(self) -> bool:
        return self.left is None and self.right is None


class HuffmanMinHeap:
    """
    A custom binary Min-Heap implementation from scratch.
    Used as the priority queue for building the Huffman Tree.
    """
    def __init__(self):
        self.heap: list[HuffmanNode] = []

    def push(self, item: HuffmanNode):
        self.heap.append(item)
        self._bubble_up(len(self.heap) - 1)

    def pop(self) -> HuffmanNode:
        if not self.heap:
            raise IndexError("pop from empty heap")
        if len(self.heap) == 1:
            return self.heap.pop()
        
        root = self.heap[0]
        self.heap[0] = self.heap.pop()
        self._bubble_down(0)
        return root

    def peek(self) -> HuffmanNode | None:
        if not self.heap:
            return None
        return self.heap[0]

    def __len__(self) -> int:
        return len(self.heap)

    def _bubble_up(self, idx: int):
        parent = (idx - 1) // 2
        while idx > 0 and self.heap[idx] < self.heap[parent]:
            self.heap[idx], self.heap[parent] = self.heap[parent], self.heap[idx]
            idx = parent
            parent = (idx - 1) // 2

    def _bubble_down(self, idx: int):
        n = len(self.heap)
        while 2 * idx + 1 < n:
            left = 2 * idx + 1
            right = 2 * idx + 2
            smallest = left
            if right < n and self.heap[right] < self.heap[left]:
                smallest = right
            if self.heap[idx] <= self.heap[smallest]:
                break
            self.heap[idx], self.heap[smallest] = self.heap[smallest], self.heap[idx]
            idx = smallest


def build_huffman_tree(frequencies: dict[int, int]) -> HuffmanNode | None:
    """
    Constructs the Huffman Tree using the custom Min Heap.
    """
    heap = HuffmanMinHeap()
    for char, freq in frequencies.items():
        if freq > 0:
            heap.push(HuffmanNode(char, freq))

    if len(heap) == 0:
        return None

    # Handle case with only 1 unique byte in the source file
    if len(heap) == 1:
        node = heap.pop()
        # Create a parent dummy node so code generation traversal functions correctly
        return HuffmanNode(None, node.freq, left=node, right=None)

    while len(heap) > 1:
        node1 = heap.pop()
        node2 = heap.pop()
        parent = HuffmanNode(None, node1.freq + node2.freq, left=node1, right=node2)
        heap.push(parent)

    return heap.pop()


def generate_codes(root: HuffmanNode | None) -> dict[int, str]:
    """
    Generates prefix-free Huffman codes by traversing the Huffman tree.
    """
    codes = {}
    if root is None:
        return codes

    # Special handling for tree with only one leaf node
    if root.left and root.right is None:
        codes[root.left.char] = "0"
        return codes

    def _traverse(node: HuffmanNode, current_code: str):
        if node.is_leaf():
            codes[node.char] = current_code
            return
        if node.left:
            _traverse(node.left, current_code + "0")
        if node.right:
            _traverse(node.right, current_code + "1")

    _traverse(root, "")
    return codes


def compress_bytes(data: bytes) -> bytes:
    """
    Compresses raw bytes into Huffman coded bytearray with header metadata.
    
    Binary Format specification:
    - 4 Bytes: Magic header "HUFF"
    - 2 Bytes: Number of active frequency table entries (Big-Endian)
    - For each entry:
        - 1 Byte: Character/Byte value
        - 4 Bytes: Character frequency count (Big-Endian)
    - 1 Byte: Number of padding bits added at the end (0-7)
    - Remaining bytes: Coded bitstream
    """
    if not data:
        # Return standard empty header structure
        return b"HUFF" + b"\x00\x00" + b"\x00"

    # Count frequencies
    freq = {}
    for b in data:
        freq[b] = freq.get(b, 0) + 1

    root = build_huffman_tree(freq)
    codes = generate_codes(root)

    # Encode data into bit string
    bit_parts = [codes[b] for b in data]
    bit_string = "".join(bit_parts)

    # Determine padding bits
    padding = (8 - len(bit_string) % 8) % 8
    bit_string += "0" * padding

    # Convert bit stream to byte array
    compressed_bytes = bytearray()
    for i in range(0, len(bit_string), 8):
        byte_val = int(bit_string[i:i+8], 2)
        compressed_bytes.append(byte_val)

    # Construct the binary header
    header = bytearray(b"HUFF")
    
    # Write number of entries
    active_freqs = {char: f for char, f in freq.items() if f > 0}
    header.extend(len(active_freqs).to_bytes(2, "big"))

    # Write frequency table entries
    for char, f in active_freqs.items():
        header.append(char)
        header.extend(f.to_bytes(4, "big"))

    # Write padding count
    header.append(padding)
    # Append actual bitstream bytes
    header.extend(compressed_bytes)

    return bytes(header)


def decompress_bytes(data: bytes) -> bytes:
    """
    Decompresses custom Huffman binary format back to raw bytes.
    """
    if len(data) < 7:
        raise ValueError("Invalid Huffman data: too short")

    if data[:4] != b"HUFF":
        raise ValueError("Invalid Huffman data: invalid magic header")

    num_entries = int.from_bytes(data[4:6], "big")
    offset = 6

    # Reconstruct frequency table
    freq = {}
    for _ in range(num_entries):
        if offset + 5 > len(data):
            raise ValueError("Invalid Huffman data: header truncated")
        char = data[offset]
        f = int.from_bytes(data[offset+1:offset+5], "big")
        freq[char] = f
        offset += 5

    if num_entries == 0:
        return b""

    if offset >= len(data):
        raise ValueError("Invalid Huffman data: padding info missing")

    padding = data[offset]
    offset += 1

    compressed_payload = data[offset:]

    # Calculate total expected characters to stop exact decoding, ignoring padding bits
    total_expected = sum(freq.values())

    # Build the tree from the reconstructed frequency table
    root = build_huffman_tree(freq)
    if root is None:
        return b""

    # Special case: file contains only 1 unique repeating byte
    if root.left and root.right is None:
        char = root.left.char
        return bytes([char] * total_expected)

    if not compressed_payload:
        return b""

    # Unpack bytes to bit string
    bit_parts = [f"{b:08b}" for b in compressed_payload]
    bit_string = "".join(bit_parts)

    if padding > 0:
        bit_string = bit_string[:-padding]

    # Decode path traversal
    decoded = bytearray()
    curr = root
    decoded_count = 0

    for bit in bit_string:
        if decoded_count >= total_expected:
            break
        if bit == "0":
            curr = curr.left
        else:
            curr = curr.right

        if curr.is_leaf():
            decoded.append(curr.char)
            decoded_count += 1
            curr = root

    return bytes(decoded)
