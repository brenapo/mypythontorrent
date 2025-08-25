# tracker.py
import struct, socket
from urllib.parse import urlencode, quote_from_bytes
import aiohttp, bencodepy

class TrackerClient:
    def __init__(self, torrent, peer_id: str, port: int = 6881):
        self.torrent, self.peer_id, self.port = torrent, peer_id, port

    async def announce(self, uploaded=0, downloaded=0, left=None):
        left = self.torrent.length if left is None else left
        params = dict(
            info_hash = quote_from_bytes(self.torrent.info_hash),
            peer_id   = self.peer_id,
            port      = self.port,
            uploaded  = uploaded,
            downloaded= downloaded,
            left      = left,
            compact   = 1
        )
        url = f"{self.torrent.announce}?{urlencode(params)}"
        async with aiohttp.ClientSession() as s:
            async with s.get(url) as r:
                r.raise_for_status()
                data = await r.read()

        resp = bencodepy.decode(data)
        interval = int(resp.get(b'interval', 1800))
        peers_bin = resp[b'peers']

        peers = []
        for i in range(0, len(peers_bin), 6):
            ip = socket.inet_ntoa(peers_bin[i:i+4])
            port = struct.unpack('!H', peers_bin[i+4:i+6])[0]
            peers.append((ip, port))
        return interval, peers
