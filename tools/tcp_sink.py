#!/usr/bin/env python3
"""Loopback TCP connect sink for benchmarking the Blood attack package.

Each worker owns a listening socket on 127.0.0.1:PORT with SO_REUSEPORT and a large backlog.
A blocking accept loop immediately accepts and closes every connection (FIN close, no payload
I/O), counting accepted handshakes and accept errors. Workers keep local counters and report
them over a pipe when the parent sends SIGTERM. The parent prints one READY line and one
final JSON line with accepted connections, errors/timeouts, and rates.
"""
import argparse
import json
import multiprocessing as mp
import os
import signal
import socket
import sys
import time

STOP = False


def _stop(_signum, _frame):
    global STOP
    STOP = True


def worker(port, backlog, conn):
    class StopNow(Exception):
        pass

    def _worker_stop(_signum, _frame):
        raise StopNow()

    signal.signal(signal.SIGINT, _worker_stop)
    signal.signal(signal.SIGTERM, _worker_stop)
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    srv.bind(("127.0.0.1", port))
    srv.listen(backlog)
    conn.send({"ready": True, "port": srv.getsockname()[1], "backlog": backlog})
    accepted = 0
    errors = 0
    first_at = 0.0
    last_at = 0.0
    accept = srv.accept
    try:
        while True:
            try:
                c, _addr = accept()
            except StopNow:
                raise
            except OSError:
                errors += 1
                continue
            now = time.monotonic()
            if first_at == 0.0:
                first_at = now
            last_at = now
            accepted += 1
            try:
                c.close()
            except OSError:
                errors += 1
    except StopNow:
        pass
    finally:
        srv.close()
    conn.send({"accepted": accepted, "errors": errors, "first_at": first_at, "last_at": last_at})
    conn.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=19002)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--backlog", type=int, default=4096)
    ap.add_argument("--duration", type=float, default=0.0)
    args = ap.parse_args()
    if args.workers < 1:
        ap.error("--workers must be >= 1")

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)
    ctx = mp.get_context("fork")
    procs = []
    conns = []
    port = args.port
    for _ in range(args.workers):
        parent_conn, child_conn = ctx.Pipe(duplex=False)
        p = ctx.Process(target=worker, args=(port, args.backlog, child_conn), daemon=False)
        p.start()
        child_conn.close()
        procs.append(p)
        conns.append(parent_conn)
    for c in conns:
        msg = c.recv()
        port = msg["port"]
    ready_at = time.monotonic()
    print(json.dumps({"ready": True, "port": port, "workers": args.workers, "backlog": args.backlog}), flush=True)

    deadline = ready_at + args.duration if args.duration > 0 else 0.0
    while not STOP:
        if deadline and time.monotonic() >= deadline:
            break
        time.sleep(0.01)
    stopped_at = time.monotonic()
    for p in procs:
        try:
            os.kill(p.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    results = [c.recv() for c in conns]
    for c in conns:
        c.close()
    for p in procs:
        p.join(timeout=2.0)
        if p.is_alive():
            p.kill()
            p.join()

    accepted = sum(r["accepted"] for r in results)
    errors = sum(r["errors"] for r in results)
    starts = [r["first_at"] for r in results if r["accepted"] > 0]
    ends = [r["last_at"] for r in results if r["accepted"] > 0]
    active = max(max(ends) - min(starts), 0.0) if starts else 0.0
    wall = max(stopped_at - ready_at, 0.0)
    span = active if active > 0.0 else wall
    out = {
        "workers": args.workers,
        "accepted": accepted,
        "errors": errors,
        "active_s": round(active, 6),
        "wall_s": round(wall, 6),
        "conns_s": round(accepted / span, 1) if span > 0 else 0.0,
        "per_worker_accepted": [r["accepted"] for r in results],
    }
    print(json.dumps(out), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
