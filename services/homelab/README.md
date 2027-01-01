# Optional CoolCode checks from home

Run this on a **separate Linux host** with Docker Engine and Docker Compose v2. A home connection gives an independent view of the public site during a VPS outage. Production never calls the homelab. No site keys, database access, Docker socket mounts, host networking or changes to the VPS are needed.

| Target | Interval | Successful response |
| --- | --- | --- |
| [Homepage](https://coolcode.ca/) | 3 minutes | HTTPS 200 and a CoolCode page title |
| [VPS counter](https://intake.coolcode.ca/total) | 3 minutes | HTTPS 200 with a reviewed opens count and timestamp |
| [Worker backup](https://coolcode-preview-counter.jeffdyer.workers.dev/total) | 30 minutes | Same check against the fallback snapshot |

One continuously running copy schedules 480 checks per day for each primary target and 48 for the backup. These GETs appear in HTTP logs and the backup uses Worker requests. The monitor never posts events, runs page scripts, sends credentials or follows redirects. The counter checks look for expected text. They cannot prove freshness, accuracy, bot detection or successful event delivery. TLS expiry describes the chain presented to the home connection. Check Apache separately for origin certificate renewal.

## Install and check

From a checkout of this repository on the home host, run the following once. Only the pull needs registry access. The check validates Compose, the Prometheus config and alert rules, and the exporter config. It uses cached images with networking disabled and never starts the stack.

```sh
cd services/homelab
docker compose pull
sh check.sh
```

If the check fails, resolve the error first. On SELinux hosts use an appropriate container-readable label on these three dedicated YAML mounts. The configuration files must be readable by the unprivileged containers.

## Start and view

```sh
docker compose up -d --pull never
docker compose ps
docker compose logs --tail 25
```

Only Prometheus binds a host port, on IPv4 loopback. The exporter stays on the Compose network. Keep the host and other local users trusted. The UI has no password. Do not publish either service or forward router ports.

Run this from your workstation, replacing `user@home-host` with the SSH destination. Leave the terminal open.

```sh
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:19090:127.0.0.1:9090 user@home-host
```

Open [Targets](http://127.0.0.1:19090/targets), [Alerts](http://127.0.0.1:19090/alerts) and [Query](http://127.0.0.1:19090/query). A green scrape means Prometheus reached the exporter. Check `probe_success` for the result of the actual website request. Allow one interval for the first sample. Use a 35-minute lookback so the slower Worker check stays visible.

| Query | Meaning |
| --- | --- |
| `last_over_time(probe_success[35m])` | 1 passed, 0 failed, absent means no recent sample |
| `last_over_time(probe_http_status_code[35m])` | Last HTTP response code |
| `last_over_time(probe_duration_seconds[35m])` | Last end-to-end probe duration in seconds |
| `(last_over_time(probe_ssl_earliest_cert_expiry[35m]) - time()) / 86400` | Days to the first certificate expiry in the chain |

Alerts flag collection failures, failed responses, slow primary endpoints and certificates expiring within 21 days. These warnings appear only in the local UI. No email or webhook is configured. A Worker outage between 30-minute checks can go undetected. A single failed Worker sample can remain visible until the next check. If all three fail together, check home internet and DNS first. A powered-off homelab cannot monitor an outage.

## Stop or disable

From this directory, `docker compose stop` pauses checks. Use `docker compose start` to resume. To remove both containers and their startup policy while preserving the named history volume, run `docker compose down`. Prometheus keeps approximately 30 days of metrics. After editing files, run `sh check.sh` and then `docker compose up -d --pull never --force-recreate` to reload them.
