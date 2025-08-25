# peer.py
import asyncio, struct, logging

LOG = logging.getLogger("peer")

PSTR = b"BitTorrent protocol"
BLOCK_LEN = 2**14  # 16 KiB por convenção

class PeerConnection:
    def __init__(self, ip, port, torrent, peer_id, piece_manager):
        self.ip, self.port = ip, port
        self.torrent, self.peer_id = torrent, peer_id
        self.pm = piece_manager
        self.reader = self.writer = None
        self.choked = True

    async def run(self):
        LOG.info("Abrindo TCP para %s:%d", self.ip, self.port)
        self.reader, self.writer = await asyncio.wait_for(
            asyncio.open_connection(self.ip, self.port), timeout=10
        )
        await asyncio.wait_for(self._handshake(), timeout=10)
        LOG.info("Handshake OK com %s:%d", self.ip, self.port)
        await self._send_interested()
        await self._loop()

    async def _handshake(self):
        hs = struct.pack("!B", len(PSTR)) + PSTR + b"\x00"*8 + self.torrent.info_hash + self.peer_id.encode()
        self.writer.write(hs); await self.writer.drain()

        pstrlen = (await self.reader.readexactly(1))[0]
        if pstrlen != len(PSTR): raise ConnectionError("pstrlen inválido")
        pstr = await self.reader.readexactly(pstrlen)
        await self.reader.readexactly(8)             # reserved
        info_hash = await self.reader.readexactly(20)
        await self.reader.readexactly(20)            # peer_id remoto

        if pstr != PSTR or info_hash != self.torrent.info_hash:
            raise ConnectionError("handshake rejeitado")

    async def _loop(self):
        while not self.pm.complete():
            # se o peer ficar mudo, isso vai levantar exceção -> client mostra no log
            length = struct.unpack("!I", await self.reader.readexactly(4))[0]
            if length == 0:  # keep-alive
                continue
            msg_id = (await self.reader.readexactly(1))[0]
            payload = await self.reader.readexactly(length-1) if length > 1 else b""

            if msg_id == 0:          # choke
                self.choked = True
                LOG.debug("%s:%d -> choke", self.ip, self.port)
            elif msg_id == 1:        # unchoke
                self.choked = False
                LOG.debug("%s:%d -> unchoke", self.ip, self.port)
                await self._maybe_request()
            elif msg_id == 5:        # bitfield
                self.pm.add_peer_bitfield(self.ip, payload)
            elif msg_id == 4:        # have
                index = struct.unpack("!I", payload)[0]
                self.pm.on_have(self.ip, index)
                await self._maybe_request()
            elif msg_id == 7:        # piece
                index = struct.unpack("!I", payload[:4])[0]
                begin = struct.unpack("!I", payload[4:8])[0]
                block = payload[8:]
                if self.pm.on_block(index, begin, block):
                    LOG.debug("%s:%d -> peça %d avançou", self.ip, self.port, index)
                    await self._maybe_request()
            else:
                # outras mensagens: not interested(3), request(6), cancel(8)...
                LOG.debug("%s:%d -> msg id=%d (%d bytes)", self.ip, self.port, msg_id, len(payload))

    async def _send_interested(self):
        self.writer.write(struct.pack("!IB", 1, 2))  # length=1, id=2
        await self.writer.drain()

    async def _request(self, index, begin, length=BLOCK_LEN):
        if self.choked: return
        self.writer.write(struct.pack("!IBIII", 13, 6, index, begin, length))
        await self.writer.drain()

    async def _maybe_request(self):
        if self.choked: return
        req = self.pm.next_request(self.ip)
        if req:
            i, off, ln = req
            LOG.debug("Request peça=%d off=%d len=%d para %s:%d", i, off, ln, self.ip, self.port)
            await self._request(i, off, ln)
