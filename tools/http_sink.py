#!/usr/bin/env python3
"""Minimal asyncio HTTP/1.1 keep-alive sink for benchmarking the Blood attack package.

Speaks just enough HTTP/1.1 for a raw L7 flood: reads requests delimited by CRLFCRLF, reads
Content-Length body bytes, answers each with a fixed 200 response carrying Content-Length: 2
and Connection: keep-alive, and leaves the connection open for the next request (pipelined
requests work because the loop reads one request at a time from the stream buffer). Counts
GETs, POSTs, request/response wire bytes, and rates; prints READY then a JSON summary on
SIGINT/SIGTERM.
"""
import argparse
import asyncio
import json
import signal
import sys
import time

RESPONSE = (
    b"HTTP/1.1 200 OK\r\n"
    b"Content-Type: text/plain\r\n"
    b"Content-Length: 2\r\n"
    b"Connection: keep-alive\r\n"
    b"\r\n"
    b"OK"
)

STATS = {
    "requests": 0,
    "gets": 0,
    "posts": 0,
    "other": 0,
    "bytes_in": 0,
    "bytes_out": 0,
    "connections": 0,
    "errors": 0,
    "parse_errors": 0,
    "first_at": 0.0,
    "last_at": 0.0,
}


def parse_content_length(head: bytes) -> int:
    lower = head.lower()
    pos = lower.find(b"\r\ncontent-length:")
    if pos < 0:
        return 0
    start = pos + len(b"\r\ncontent-length:")
    end = head.find(b"\r\n", start)
    if end < 0:
        return 0
    try:
        return int(head[start:end].strip())
    except ValueError:
        return 0


async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    STATS["connections"] += 1
    try:
        while True:
            try:
                head = await reader.readuntil(b"\r\n\r\n")
            except (asyncio.IncompleteReadError, ConnectionError, asyncio.CancelledError, OSError):
                break
            except asyncio.LimitOverrunError:
                STATS["parse_errors"] += 1
                break
            if not head:
                break
            sp = head.find(b" ")
            method = head[:sp] if sp > 0 else b""
            cl = parse_content_length(head)
            body = b""
            if cl > 0:
                try:
                    body = await reader.readexactly(cl)
                except (asyncio.IncompleteReadError, ConnectionError, asyncio.CancelledError, OSError):
                    break
            now = time.monotonic()
            if STATS["first_at"] == 0.0:
                STATS["first_at"] = now
            STATS["last_at"] = now
            STATS["requests"] += 1
            if method == b"GET":
                STATS["gets"] += 1
            elif method == b"POST":
                STATS["posts"] += 1
            else:
                STATS["other"] += 1
            STATS["bytes_in"] += len(head) + len(body)
            try:
                writer.write(RESPONSE)
                await writer.drain()
            except (ConnectionError, OSError, asyncio.CancelledError):
                STATS["errors"] += 1
                break
            STATS["bytes_out"] += len(RESPONSE)
    finally:
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass


async def amain(args) -> int:
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)

    server = await asyncio.start_server(
        handle,
        host="127.0.0.1",
        port=args.port,
        backlog=args.backlog,
        reuse_address=True,
        limit=1 << 20,
    )
    port = server.sockets[0].getsockname()[1]
    ready_at = time.monotonic()
    print(json.dumps({"ready": True, "port": port, "backlog": args.backlog, "response_bytes": len(RESPONSE)}), flush=True)

    if args.duration > 0:
        try:
            await asyncio.wait_for(stop.wait(), timeout=args.duration)
        except asyncio.TimeoutError:
            pass
    else:
        await stop.wait()
    stopped_at = time.monotonic()
    server.close()
    await server.wait_closed()
    # Let handler tasks observe EOF and close their transports.
    await asyncio.sleep(0.02)

    active = max(STATS["last_at"] - STATS["first_at"], 0.0) if STATS["requests"] > 1 else 0.0
    wall = max(stopped_at - ready_at, 0.0)
    span = active if active > 0.0 else wall
    out = {
        "requests": STATS["requests"],
        "gets": STATS["gets"],
        "posts": STATS["posts"],
        "other": STATS["other"],
        "connections": STATS["connections"],
        "errors": STATS["errors"],
        "bytes_in": STATS["bytes_in"],
        "bytes_out": STATS["bytes_out"],
        "active_s": round(active, 6),
        "wall_s": round(wall, 6),
        "req_s": round(STATS["requests"] / span, 1) if span > 0 else 0.0,
        "mib_in_s": round((STATS["bytes_in"] / (1024 * 1024)) / span, 3) if span > 0 else 0.0,
        "mib_out_s": round((STATS["bytes_out"] / (1024 * 1024)) / span, 3) if span > 0 else 0.0,
        "response_bytes": len(RESPONSE),
    }
    print(json.dumps(out), flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=19003)
    ap.add_argument("--backlog", type=int, default=2048)
    ap.add_argument("--duration", type=float, default=0.0)
    args = ap.parse_args()
    try:
        return asyncio.run(amain(args))
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
