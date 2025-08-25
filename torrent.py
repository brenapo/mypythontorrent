import hashlib
import bencodepy

class Torrent:
    def __init__(self, path: str):
        raw = open(path, 'rb').read()
        meta = bencodepy.decode(raw)

        self.announce = meta[b'announce'].decode()
        self.info = meta[b'info']                         # dicionário binário
        self.name = self.info[b'name'].decode()
        self.length = self.info.get(b'length')            # (mono-arquivo; multi pede + campos)
        self.piece_length = self.info[b'piece length']
        # sequência de 20 bytes por peça
        pcs = self.info[b'pieces']
        self.pieces = [pcs[i:i+20] for i in range(0, len(pcs), 20)]

        # info_hash = SHA1(bencode(info))
        self.info_hash = hashlib.sha1(bencodepy.encode(self.info)).digest()
