# ====== Code Summary ======
# Behaviour of ContentHasher: Dropbox's block hash, the same whatever the chunking, and an exact
# size check of an open file.

# ====== Standard Library Imports ======
import hashlib
import io

# ====== Third-Party Library Imports ======
from dropbox_server.libs.content_hash import BLOCK_SIZE, ContentHasher


def test_the_hash_is_dropbox_block_hash_whatever_the_chunks():
    data = b"a" * BLOCK_SIZE + b"tail"
    blocks = hashlib.sha256(data[:BLOCK_SIZE]).digest() + hashlib.sha256(b"tail").digest()
    expected = hashlib.sha256(blocks).hexdigest()
    assert ContentHasher.of_bytes(data) == expected
    hasher = ContentHasher()
    for start in range(0, len(data), 1_000_003):
        hasher.update(data[start : start + 1_000_003])
    assert hasher.hexdigest() == expected


def test_of_exactly_checks_the_size():
    assert ContentHasher.of_exactly(io.BytesIO(b"abc"), 3) == ContentHasher.of_bytes(b"abc")
    assert ContentHasher.of_exactly(io.BytesIO(b"abcd"), 3) is None
    assert ContentHasher.of_exactly(io.BytesIO(b"ab"), 3) is None
