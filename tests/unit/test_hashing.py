from __future__ import annotations

import hashlib

from app.utils.hashing import sha256_file


def test_sha256_file_hashes_file_in_chunks(tmp_path):
    content = b"abc" * 4096
    sample_path = tmp_path / "sample.pdf"
    sample_path.write_bytes(content)

    assert sha256_file(sample_path, chunk_size=128) == hashlib.sha256(content).hexdigest()
