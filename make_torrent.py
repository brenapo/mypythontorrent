# make_torrent.py
import hashlib, bencodepy

def main():
    # arquivo "falso": 4096 bytes; 1 peça; piece length 16384
    announce = "http://127.0.0.1:8080/announce"
    name = "dummy.bin"
    length = 4096
    piece_length = 16384

    # conteúdo “virtual” usado só para calcular o hash da peça
    data = b"\x00" * length
    piece_hash = hashlib.sha1(data).digest()  # 20 bytes

    info = {
        b"name": name.encode(),
        b"length": length,
        b"piece length": piece_length,
        b"pieces": piece_hash,   # 1 peça => 20 bytes
    }
    meta = {b"announce": announce.encode(), b"info": info}

    with open("dummy.torrent", "wb") as f:
        f.write(bencodepy.encode(meta))

    print("Gerado: dummy.torrent (announce -> 127.0.0.1:8080)")

if __name__ == "__main__":
    main()
