# Vervet · Three sites, one chain

[Watch the outage replay](https://danieldemissie.com/showcase/vervet-regtest/) · [Read the controller](fleet.py) · [Inspect the recorded run](site/run.json)

I founded Vervet Computation and worked on private Bitcoin mining infrastructure across three sites in Ethiopia. This project reconstructs one operational decision from that work. **When a node comes back online, how do you know it is ready to work?**

![Two sites remain online as Cinder covers a batch of blocks](docs/preview.jpg)

## Field case study · 2022–24

My work covered equipment procurement, physical deployment, network setup, software for distributed mining and operating costs. A machine reporting that it is running tells an operator little about the work it can safely take on. Its local copy of the chain can lag behind the rest of the fleet.

For this reconstruction I made recovery observable. A Python controller starts three Bitcoin Core processes. Two connect to the same hub over loopback. The controller assigns a short batch to each site, stops one worker and assigns the next batch to a surviving worker. When the missing node returns, the controller waits for its best block hash to match the expected hash before the node receives another batch.

| Checkpoint | Online | Block height | Evidence |
| --- | ---: | ---: | --- |
| Initial rotation | 3 | 12 | Four blocks generated per site |
| Bale stops | 2 | 12 | Its process is down and its data directory remains |
| Cinder covers the next batch | 2 | 16 | Both online nodes agree |
| Bale rejoins | 3 | 16 | The exact chain tip matches before the next assignment |
| Work resumes | 3 | 20 | All three nodes report the same tip |

These numbers come from the included test run. The names are fictional. The test uses Bitcoin Core's regression test network and software block generation. The field story is a first-person account. The simulation does not measure past production throughput, cost, uptime or profit.

## Reproduce

Use Python 3.10+ and [Bitcoin Core](https://bitcoincore.org/) with both executables on PATH. Tested with Core 30.2 on macOS. See the [regtest overview](https://developer.bitcoin.org/examples/testing.html).

```sh
python3 -m unittest -v
VERVET_TEST=1 python3 -m unittest -v
python3 fleet.py --batch 4 --output site/run.json
python3 -m http.server 8080 --bind 127.0.0.1 --directory site
```

Open [the local replay](http://127.0.0.1:8080/). The first command validates the recording and local constraints. The second also boots a real three-node network. Each run creates new block timestamps and hashes. Compare the heights, generation totals and agreement at each checkpoint.

The controller uses ephemeral directories, loopback peer and RPC bindings, disabled wallets, explicit peer connections and bounded batches. It cleans up processes and data at exit. No wallet keys, public pool, real rewards or external mining service are involved.

## Design limits

One controller coordinates the test. Losing the hub, process crashes mid-batch, competing tips, hardware telemetry and site power interruptions would require additional fault tests. A production system would also need hardware-specific work distribution and separate monitoring. This is a fresh implementation created with AI coding assistance. Historical infrastructure code and private logs are excluded.
