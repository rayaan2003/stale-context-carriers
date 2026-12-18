"""Block outbound network when DRIFT_NO_NETWORK=1. Loopback and unix sockets still work."""

import os

if os.environ.get("DRIFT_NO_NETWORK") == "1":
    import socket

    _LOCAL = ("127.0.0.1", "::1", "localhost", "0.0.0.0", "")
    _connect = socket.socket.connect
    _connect_ex = socket.socket.connect_ex
    _getaddrinfo = socket.getaddrinfo

    def _check(address):
        if isinstance(address, tuple) and address and address[0] not in _LOCAL:
            raise OSError(f"network blocked by the drift harness: {address!r}")

    def connect(self, address):
        _check(address)
        return _connect(self, address)

    def connect_ex(self, address):
        _check(address)
        return _connect_ex(self, address)

    def getaddrinfo(host, *args, **kwargs):
        if host not in _LOCAL and host is not None:
            raise socket.gaierror(f"network blocked by the drift harness: {host!r}")
        return _getaddrinfo(host, *args, **kwargs)

    socket.socket.connect = connect
    socket.socket.connect_ex = connect_ex
    socket.getaddrinfo = getaddrinfo
