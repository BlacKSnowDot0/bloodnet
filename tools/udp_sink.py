#!/usr/bin/env python3
"""Loopback UDP sink for benchmarking the Blood attack package.

Binds one blocking UDP socket on 127.0.0.1:PORT with a large receive buffer. The hot loop is
just `socket.recv_into()` into a preallocated 65535-byte bytearray with local integer
counters; it does no clock reads, stop-flag checks, or poll calls per packet. SIGINT,
SIGTERM, and the optional self-stop SIGALRM raise StopNow out of the blocking recv_into().
The sink prints one READY JSON line and then a final JSON line with packets, payload bytes,
first-to-stop delivery window, pps, and MiB/s.
"""
import argparse
import json
import signal
import socket
import sys
import time


class StopNow(Exception):
    pass


def _stop(_signum, _frame):
    raise StopNow()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bind", default="127.0.0.1", choices=["127.0.0.1"])
    ap.add_argument("--port", type=int, default=19001)
    ap.add_argument("--rcvbuf", type=int, default=8 * 1024 * 1024)
    ap.add_argument("--duration", type=float, default=0.0, help="optional self-stop after N seconds")
    args = ap.parse_args()

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGALRM, _stop)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, args.rcvbuf)
    except OSError:
        pass
    sock.bind((args.bind, args.port))
    sock.setblocking(True)
    actual_rcvbuf = sock.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)
    port = sock.getsockname()[1]
    ready_at = time.monotonic()
    print(json.dumps({"ready": True, "port": port, "rcvbuf": actual_rcvbuf}), flush=True)
    if args.duration > 0:
        signal.setitimer(signal.ITIMER_REAL, args.duration)

    buf = bytearray(65535)
    recv_into = sock.recv_into
    monotonic = time.monotonic
    packets = 0
    nbytes = 0
    first_at = 0.0
    try:
        while True:
            n = recv_into(buf)
            if packets == 0:
                first_at = monotonic()
            packets += 1
            nbytes += n
    except StopNow:
        pass
    except OSError:
        pass
    finally:
        stopped_at = monotonic()
        signal.setitimer(signal.ITIMER_REAL, 0.0)
        sock.close()

    wall = max(stopped_at - ready_at, 0.0)
    active = max(stopped_at - first_at, 0.0) if packets > 0 else 0.0
    span = active if active > 0.0 else wall
    out = {
        "packets": packets,
        "bytes": nbytes,
        "active_s": round(active, 6),
        "wall_s": round(wall, 6),
        "pps": round(packets / span, 1) if span > 0 else 0.0,
        "mib_s": round((nbytes / (1024 * 1024)) / span, 3) if span > 0 else 0.0,
        "rcvbuf": actual_rcvbuf,
    }
    print(json.dumps(out), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
