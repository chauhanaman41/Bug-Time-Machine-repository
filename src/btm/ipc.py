"""Linux non-blocking AF_UNIX SOCK_DGRAM IPC with SCM_CREDENTIALS verification (Doc 08 §6)."""

from __future__ import annotations

import os
import socket
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from btm.contracts.limits import EP_L04_MAX_DATAGRAM_BYTES, FR_L08_SOCKET_BUFFER_BYTES
from btm.errors import ProtocolError, SafeErrorCode

_SCM_CRED_STRUCT = struct.Struct("3i")  # Linux struct ucred { pid_t pid; uid_t uid; gid_t gid; }
_MAX_CMSG_BUF = 256


@dataclass(frozen=True)
class PeerCredentials:
    pid: int
    uid: int
    gid: int


@dataclass(frozen=True)
class ReceivedDatagram:
    payload: bytes
    credentials: PeerCredentials


@dataclass
class IPCCounters:
    sent: int = 0
    would_block: int = 0
    send_errors: int = 0
    received: int = 0
    rejected_truncated: int = 0
    rejected_creds: int = 0
    rejected_rights: int = 0
    rejected_oversize: int = 0


def _require_linux_unix_creds() -> None:
    if (
        not hasattr(socket, "AF_UNIX")
        or not hasattr(socket, "SO_PASSCRED")
        or not hasattr(socket, "SCM_CREDENTIALS")
    ):
        raise ProtocolError(
            SafeErrorCode.PLATFORM_UNSUPPORTED,
            "Linux AF_UNIX SOCK_DGRAM with SO_PASSCRED/SCM_CREDENTIALS is required.",
        )


def _close_ancillary_fds(cmsg_list: list[tuple[int, int, bytes]]) -> bool:
    """Immediately close any unexpected SCM_RIGHTS file descriptors and report presence."""
    saw_rights = False
    scm_rights = getattr(socket, "SCM_RIGHTS", 1)
    for level, ctype, cdata in cmsg_list:
        if level == socket.SOL_SOCKET and ctype == scm_rights:
            saw_rights = True
            count = len(cdata) // 4
            if count > 0:
                fds = struct.unpack_from(f"{count}i", cdata, 0)
                for fd in fds:
                    try:
                        os.close(fd)
                    except OSError:
                        pass
    return saw_rights


class UnixDatagramSender:
    """Non-blocking, queue-free AF_UNIX SOCK_DGRAM sender for the enrolled source app."""

    def __init__(self, socket_path: str | Path) -> None:
        _require_linux_unix_creds()
        self._socket_path = str(socket_path)
        self._sock: socket.socket | None = None
        self._owner_pid = os.getpid()
        self.counters = IPCCounters()

    def connect(self) -> None:
        if os.getpid() != self._owner_pid:
            raise ProtocolError(SafeErrorCode.SESSION_MISMATCH, "Forked child cannot reuse socket.")
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        try:
            sock.setblocking(False)
            try:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, FR_L08_SOCKET_BUFFER_BYTES)
            except OSError:
                pass
            sock.connect(self._socket_path)
        except OSError:
            sock.close()
            raise
        self._sock = sock

    def try_send(self, payload: bytes) -> tuple[bool, str]:
        """Attempt one non-blocking send with zero retries, queueing, or waits."""
        if os.getpid() != self._owner_pid:
            self.close()
            self.counters.send_errors += 1
            return False, "session_mismatch"
        if len(payload) > EP_L04_MAX_DATAGRAM_BYTES:
            self.counters.rejected_oversize += 1
            return False, "oversize"
        if self._sock is None:
            self.counters.send_errors += 1
            return False, "socket_unavailable"
        try:
            written = self._sock.send(payload)
        except BlockingIOError:
            self.counters.would_block += 1
            return False, "would_block"
        except OSError:
            self.counters.send_errors += 1
            return False, "socket_unavailable"
        if written != len(payload):
            self.counters.send_errors += 1
            return False, "partial_send"
        self.counters.sent += 1
        return True, "ok"

    def disable_on_fork(self) -> None:
        """Close inherited descriptor without touching peer state."""
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None

    def close(self) -> None:
        self.disable_on_fork()


class UnixDatagramReceiver:
    """Non-blocking AF_UNIX SOCK_DGRAM receiver enforcing SO_PASSCRED and MSG_TRUNC."""

    def __init__(self, socket_path: str | Path, *, dir_mode: int = 0o700) -> None:
        _require_linux_unix_creds()
        self.path = Path(socket_path)
        parent = self.path.parent
        parent.mkdir(parents=True, exist_ok=True, mode=dir_mode)
        os.chmod(parent, dir_mode)
        if parent.is_symlink():
            raise ProtocolError(SafeErrorCode.OUTPUT_PATH_UNSAFE, "Socket parent is symlink.")
        if self.path.exists() or self.path.is_symlink():
            raise ProtocolError(
                SafeErrorCode.OUTPUT_PATH_UNSAFE, "Refusing to overwrite existing socket path."
            )
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        try:
            sock.setblocking(False)
            try:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, FR_L08_SOCKET_BUFFER_BYTES)
            except OSError:
                pass
            sock.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_PASSCRED"), 1)
            sock.bind(str(self.path))
            os.chmod(self.path, 0o600)
        except OSError:
            sock.close()
            raise
        self._sock: socket.socket | None = sock
        self.counters = IPCCounters()

    def fileno(self) -> int:
        if self._sock is None:
            raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Receiver socket closed.")
        return self._sock.fileno()

    def try_recv(self) -> ReceivedDatagram | None:
        """Receive one authenticated datagram or return None when socket would block."""
        if self._sock is None:
            return None
        flags = getattr(socket, "MSG_CMSG_CLOEXEC", 0)
        max_buf = EP_L04_MAX_DATAGRAM_BYTES + 1  # Detect oversize datagrams.
        try:
            data, ancdata, msg_flags, _addr = self._sock.recvmsg(max_buf, _MAX_CMSG_BUF, flags)
        except BlockingIOError:
            return None
        except OSError:
            return None

        cmsgs: list[tuple[int, int, bytes]] = list(ancdata)
        if _close_ancillary_fds(cmsgs):
            self.counters.rejected_rights += 1
            return None
        msg_trunc = getattr(socket, "MSG_TRUNC", 0)
        msg_ctrunc = getattr(socket, "MSG_CTRUNC", 0)
        if (msg_flags & msg_trunc) or (msg_flags & msg_ctrunc):
            self.counters.rejected_truncated += 1
            return None
        if len(data) > EP_L04_MAX_DATAGRAM_BYTES:
            self.counters.rejected_oversize += 1
            return None

        scm_creds = getattr(socket, "SCM_CREDENTIALS")
        cred_msgs = [
            cdata for level, ctype, cdata in cmsgs if level == socket.SOL_SOCKET and ctype == scm_creds
        ]
        if len(cred_msgs) != 1 or len(cred_msgs[0]) != _SCM_CRED_STRUCT.size:
            self.counters.rejected_creds += 1
            return None
        pid, uid, gid = _SCM_CRED_STRUCT.unpack(cred_msgs[0])
        self.counters.received += 1
        return ReceivedDatagram(payload=data, credentials=PeerCredentials(pid=pid, uid=uid, gid=gid))

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        try:
            if self.path.exists() or self.path.is_symlink():
                self.path.unlink()
        except OSError:
            pass

    def __enter__(self) -> UnixDatagramReceiver:
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()
