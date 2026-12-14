"""Three supervised Bitcoin Core processes on an ephemeral, loopback-only network."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
from contextlib import ExitStack


def wait_for(fn, seconds=20):
    deadline = time.monotonic() + seconds
    last = None
    while time.monotonic() < deadline:
        try:
            if fn():
                return
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as err:
            last = err
        time.sleep(.12)
    raise TimeoutError(f"Cluster did not converge in {seconds}s") from last


def ports(count):
    with ExitStack() as stack:
        sockets = [stack.enter_context(socket.socket()) for _ in range(count)]
        for sock in sockets:
            sock.bind(("127.0.0.1", 0))
        return [sock.getsockname()[1] for sock in sockets]


class Site:
    def __init__(self, label, root, p2p, rpc):
        self.name, self.p2p = label, p2p
        self.folder = root / label
        self.folder.mkdir(mode=0o700)
        self.flags = ["-regtest", "-datadir=" + str(self.folder), f"-rpcport={rpc}"]
        self.process = None
        self.mined = 0

    def call(self, method, *args):
        if self.process is None or self.process.poll() is not None:
            raise RuntimeError(f"{self.name} stopped")
        command = ["bitcoin-cli", *self.flags, "-rpcconnect=127.0.0.1", method, *map(str, args)]
        result = subprocess.run(command, timeout=6, capture_output=True, text=True, check=False)
        if result.returncode:
            raise RuntimeError(f"{self.name} / {method}: " + result.stderr.strip()[-240:])
        value = result.stdout.strip()
        if value.startswith(("{", "[")):
            return json.loads(value)
        return value

    def start(self):
        cmd = ["bitcoind", *self.flags, "-listen=1", "-connect=0", "-disablewallet=1",
               "-dnsseed=0", "-fixedseeds=0", "-discover=0", "-listenonion=0",
               "-onlynet=ipv4", f"-bind=127.0.0.1:{self.p2p}", "-rpcbind=127.0.0.1",
               "-rpcallowip=127.0.0.1", "-server=1", "-printtoconsole=0", "-dbcache=16",
               "-par=1", "-natpmp=0"]
        self.process = subprocess.Popen(cmd, stdout=subprocess.DEVNULL)
        wait_for(lambda: self.call("getblockchaininfo")["chain"] == "regtest")

    def stop(self):
        p = self.process
        if p is not None and p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=12)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
        self.process = None

    def connect(self, other):
        self.call("addnode", f"127.0.0.1:{other.p2p}", "onetry")
        wait_for(lambda: int(self.call("getconnectioncount")) >= 1)

    def mine(self, count):
        if not 1 <= count <= 50 or self.call("getblockchaininfo")["chain"] != "regtest":
            raise ValueError("Only bounded regtest batches are allowed")
        # Destination is a test-only witness program. There is no wallet or private key.
        witness = hashlib.sha256(self.name.encode()).hexdigest()[:40]
        address = self.call("decodescript", "0014" + witness)["address"]
        blocks = self.call("generatetoaddress", count, address)
        if len(blocks) != count:
            raise RuntimeError("Partial mining batch")
        self.mined += count
        return blocks[-1]


def exercise(batch=4):
    if not (1 <= batch <= 50):
        raise ValueError("Choose 1 to 50 blocks per batch")
    for tool in ("bitcoind", "bitcoin-cli"):
        if not shutil.which(tool):
            raise FileNotFoundError(f"Install Bitcoin Core and put {tool} on PATH")
    version = subprocess.check_output(["bitcoind", "--version"], text=True).splitlines()[0]
    events = []
    with tempfile.TemporaryDirectory(prefix="vervet-regtest-") as directory, ExitStack() as stop:
        slots = ports(6)
        sites = [Site(name, Path(directory), *slots[i * 2:i * 2 + 2])
                 for i, name in enumerate(("Atlas", "Bale", "Cinder"))]
        a, b, c = sites
        for site in sites:
            stop.callback(site.stop)
            site.start()
        b.connect(a)
        c.connect(a)
        expected = a.call("getbestblockhash")

        def sample(label):
            live = [s for s in sites if s.process]
            wait_for(lambda: all(s.call("getbestblockhash") == expected for s in live))
            rows = []
            for s in sites:
                info = s.call("getblockchaininfo") if s.process else None
                rows.append(dict(site=s.name, height=info["blocks"] if info else None,
                                 generated=s.mined, peers=int(s.call("getconnectioncount")) if info else 0,
                                 tip=info["bestblockhash"] if info else None))
            if any(r["height"] != sum(s.mined for s in sites) for r in rows if r["tip"]):
                raise RuntimeError("Chain height mismatch")
            events.append(dict(note=label, nodes=rows))

        sample("Three sites connected on an empty private chain.")
        for site in sites:
            expected = site.mine(batch)
            sample(f"{site.name} produced {batch} blocks. All sites verified the new tip.")
        b.stop()
        wait_for(lambda: int(a.call("getconnectioncount")) == 1)
        sample("Bale stopped. Its data directory is intact.")
        expected = c.mine(batch)
        sample(f"Cinder covered the next {batch} blocks while Bale was offline.")
        b.start()
        b.connect(a)
        sample("Bale rejoined from disk and downloaded the missing blocks.")
        expected = b.mine(batch)
        sample("Bale resumed mining. All three sites report the same block hash.")
    return dict(network="regtest", implementation=version, batch=batch, events=events)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=int, default=4)
    parser.add_argument("--output", type=Path)
    opts = parser.parse_args()
    document = json.dumps(exercise(opts.batch), indent=2) + "\n"
    if opts.output:
        opts.output.write_text(document, encoding="utf-8")
    else:
        print(document)

