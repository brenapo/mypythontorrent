# client.py
import asyncio, random, logging, sys
from torrent import Torrent
from tracker import TrackerClient
from pieces import PieceManager
from peer import PeerConnection

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
LOG = logging.getLogger("client")

def gen_peer_id(prefix='PC', version='0001'):
    suf = ''.join(str(random.randint(0,9)) for _ in range(12))
    return f'-{prefix}{version}-{suf}'

async def run(path: str, max_workers: int = 30):
    LOG.info("Abrindo .torrent: %s", path)
    t = Torrent(path)
    pm = PieceManager(t)
    peer_id = gen_peer_id()
    tracker = TrackerClient(t, peer_id)

    LOG.info("Anunciando no tracker: %s", t.announce)
    try:
        interval, peers = await tracker.announce(left=t.length)
    except Exception as e:
        LOG.exception("Falha ao contatar o tracker")
        return

    LOG.info("Tracker OK. interval=%ss, peers=%d", interval, len(peers))
    if not peers:
        LOG.warning("Nenhum peer retornado. Tente outro .torrent mais semeado.")
        return

    q = asyncio.Queue()
    for p in peers:
        q.put_nowait(p)

    async def worker(wid: int):
        while not pm.complete():
            ip, port = await q.get()
            try:
                LOG.info("[W%02d] Conectando %s:%d", wid, ip, port)
                pc = PeerConnection(ip, port, t, peer_id, pm)
                await pc.run()  # handshake + loop
            except Exception:
                LOG.exception("[W%02d] Erro no peer %s:%d", wid, ip, port)
            finally:
                q.task_done()

    workers = [asyncio.create_task(worker(i+1)) for i in range(min(max_workers, len(peers)))]

    async def refresh():
        nonlocal interval
        while not pm.complete():
            await asyncio.sleep(interval)
            try:
                _, newer = await tracker.announce()
                LOG.info("Re‑announce: +%d peers", len(newer))
                for p in newer: q.put_nowait(p)
            except Exception:
                LOG.exception("Falha no re‑announce")

    refresher = asyncio.create_task(refresh())
    await q.join()
    for w in workers: w.cancel()
    refresher.cancel()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python client.py \"C:\\caminho\\arquivo.torrent\"")
        sys.exit(1)
    asyncio.run(run(sys.argv[1]))
