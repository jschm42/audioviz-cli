"""Sockets for a studio with accounts: it has to own its port on every local address.

Browsers look for clipweaver.localhost on 127.0.0.1 and on ::1. Another user of this computer
who listens on one of them would get the passwords.
"""

from __future__ import annotations

import errno
import socket
import sys

from clipweaver.config import ConfigError

NO_IPV6 = {errno.EADDRNOTAVAIL, errno.EAFNOSUPPORT}


def _listen(family: int, address: str, port: int) -> socket.socket:
    sock = socket.socket(family, socket.SOCK_STREAM)
    try:
        if sys.platform == "win32":
            # Else others could take over 127.0.0.1 although this socket has 0.0.0.0.
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if family == socket.AF_INET6:
            sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        sock.bind((address, port))
        sock.listen()
    except OSError:
        sock.close()
        raise
    return sock


def _addresses(host: str, port: int) -> list[tuple[int, str]]:
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ConfigError(f"Unknown address for --host: {host}") from exc
    addresses = [(int(family), str(target[0])) for family, _, _, _, target in found]
    for family, everywhere, local in (
        (socket.AF_INET, "0.0.0.0", "127.0.0.1"),  # noqa: S104 - only compared
        (socket.AF_INET6, "::", "::1"),
    ):
        if (family, everywhere) not in addresses:
            addresses.append((family, local))
    return list(dict.fromkeys(addresses))


def open_sockets(host: str, port: int) -> list[socket.socket]:
    """Listens on the host and on both loopback addresses, or raises ConfigError."""
    sockets: list[socket.socket] = []
    for family, address in _addresses(host, port):
        try:
            sockets.append(_listen(family, address, port))
        except OSError as exc:
            if address == "::1" and exc.errno in NO_IPV6:
                continue  # Without IPv6 nobody else can listen there either.
            for sock in sockets:
                sock.close()
            raise ConfigError(
                f"Cannot listen on {address}, port {port}: {exc.strerror}. "
                "Another program may use the port. Stop it or choose another one with --port."
            ) from exc
    return sockets
