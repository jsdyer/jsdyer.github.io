# One-time reporting pressure check

Run this optional check as root on the reporting VPS during normal use or a busy spell. From the checked-out repository on AlmaLinux 10, run

```sh
python3 -I services/reporting-vps/pressure.py --seconds 10
```

A standalone copy works with `python3 -I pressure.py --seconds 10`. No installation, timer, new key or restart is needed. To compare conditions, take another sample later, using the same interval. A longer sample can include a periodic review or checkpoint.

The script takes two snapshots. It inspects the reporting container through the local Docker socket and reads Linux cgroup v2 counters, file metadata, filesystem free space and the receiver’s existing status file. It never opens the databases, requests a checkpoint, sends test traffic or contacts Cloudflare. It prints only timings, counts, sizes, status flags and fixed labels. It does not retain a history.

## Reading a sample

- **Container CPU** measures CPU time divided by elapsed time. 100% means one logical CPU busy on average. Several threads can use more.
- **Time waiting** is the change in the kernel’s `some` pressure totals divided by elapsed time. CPU and I/O pressure can overlap. They describe periods with stalled work in the container. They cannot identify the cause or measure SQLite lock waits.
- **Kernel writes** sums the changes in `io.stat` write bytes across reported devices for this container. This includes work outside SQLite. Buffered writes can land later and stacked devices can count the same work more than once. These figures cannot measure physical SSD writes, device wear or host-wide activity.
- **Database and WAL sizes** show changes in file length. SQLite can reuse space, so unchanged sizes can accompany substantial writes. A missing WAL may simply be closed. Free space includes other users of the same filesystem.
- **Queue and heartbeat** come from two receiver status snapshots. A stale heartbeat makes the queue reading less useful. A growing queue across several checks warrants investigation, especially alongside receiver errors or rising pressure. Two quiet snapshots cannot rule out a brief backlog.

Unavailable readings remain unknown. A restart, a changed device list, missing counters or limited permissions can interrupt a comparison. The script expects the existing rootful Docker deployment at `/var/lib/coolcode-reporting` and the Docker CLI at `/usr/bin/docker`.

## Maintenance

Change the local paths in [pressure.py](pressure.py) if the host layout changes. Run the synthetic checks from the repository root before publishing changes.

```sh
python3 -B -m unittest discover -s tests -p test_reporting_pressure.py -v
```

Publish the script, this note and its tests together. Copy the reviewed script from the chosen Git revision when needed. It runs independently of the receiver image and the host-health timer.
