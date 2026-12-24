#!/usr/bin/env python3
"""Minimal telnet admin client for the bloodnet C2 demo."""
import socket, sys, time, re

IAC = 255

def strip_iac(data: bytes) -> bytes:
    out = bytearray(); i = 0
    while i < len(data):
        b = data[i]
        if b == IAC:
            if i + 1 < len(data) and data[i + 1] == IAC:
                out.append(IAC); i += 2
            elif i + 1 < len(data) and data[i + 1] in (251, 252, 253, 254):
                i += 3
            elif i + 1 < len(data) and data[i + 1] == 250:
                j = data.find(bytes([IAC, 240]), i + 2)
                i = len(data) if j < 0 else j + 2
            else:
                i += 2
        else:
            out.append(b); i += 1
    return bytes(out)

def main():
    port = int(sys.argv[1]); password = sys.argv[2]; steps = sys.argv[3:]
    s = socket.create_connection(("127.0.0.1", port), timeout=5)
    s.settimeout(0.4)
    log = []

    def drain(seconds=0.5):
        end = time.time() + seconds
        while time.time() < end:
            try:
                d = s.recv(65536)
                if not d: break
                log.append(d)
            except socket.timeout:
                pass

    drain(0.5)
    # Telnet client negotiation: WILL ECHO, WILL SGA, DO SGA
    s.sendall(bytes([IAC, 251, 1, IAC, 251, 3, IAC, 253, 3]))
    drain(0.2)
    s.sendall((password + "\r\n").encode())
    drain(0.6)
    for st in steps:
        if st.startswith("SLEEP "):
            time.sleep(float(st.split(" ", 1)[1])); drain(0.3); continue
        s.sendall((st + "\r\n").encode())
        drain(0.7)
    s.close()
    text = b"".join(log)
    cleaned = strip_iac(text).decode("utf-8", "replace")
    # show the raw IAC bytes of the server greeting once, then cleaned transcript
    print("RAW_FIRST_16:", b"".join(log)[:16].hex() if log else "")
    print(cleaned, end="")

if __name__ == "__main__":
    main()
