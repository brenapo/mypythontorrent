# pieces.py
import os, hashlib

BLOCK_LEN = 2**14

class PieceManager:
    def __init__(self, torrent, download_path: str | None = None):
        self.torrent = torrent
        self.piece_len = torrent.piece_length
        self.total = len(torrent.pieces)
        self.have = [False] * self.total
        self.inflight = set()                 # (index, begin)
        self.buffers = {}                     # index -> {begin: bytes}
        self.peer_bitfields = {}
        self.path = download_path or torrent.name

        # prepara arquivo destino
        mode = "r+b" if os.path.exists(self.path) else "wb"
        self.fp = open(self.path, mode)
        if mode == "wb":
            self.fp.truncate(torrent.length)

    def complete(self) -> bool:
        return all(self.have)

    def add_peer_bitfield(self, peer, bitfield: bytes):
        self.peer_bitfields[peer] = bitfield

    def on_have(self, peer, index: int):
        # (no mínimo, registre que o peer tem essa peça)
        pass

    def _piece_size(self, index: int) -> int:
        if index < self.total - 1:
            return self.piece_len
        return self.torrent.length - self.piece_len * (self.total - 1)

    def next_request(self, peer):
        # estratégia mínima: primeira peça que eu não tenho
        for idx in range(self.total):
            if self.have[idx]: continue
            size = self._piece_size(idx)
            off = 0
            while off < size:
                ln = min(BLOCK_LEN, size - off)
                key = (idx, off)
                if key not in self.inflight:
                    self.inflight.add(key)
                    return (idx, off, ln)
                off += ln
        return None

    def on_block(self, index: int, begin: int, block: bytes) -> bool:
        buf = self.buffers.setdefault(index, {})
        buf[begin] = block

        size = self._piece_size(index)
        expected_offsets = list(range(0, size, BLOCK_LEN))
        if all(off in buf for off in expected_offsets):
            data = b"".join(buf[off] for off in expected_offsets)
            if hashlib.sha1(data).digest() == self.torrent.pieces[index]:
                self.fp.seek(index * self.piece_len)
                self.fp.write(data)
                self.have[index] = True
            del self.buffers[index]
            # libera pedidos “em voo” desta peça
            self.inflight = {k for k in self.inflight if k[0] != index}
            return True
        return False
