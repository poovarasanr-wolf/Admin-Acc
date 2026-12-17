"""Host discovery: ICMP reachability, DNS and ARP-based MAC resolution."""

from __future__ import annotations

import ipaddress
import platform
import re
import socket
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Iterable

from ..core.models import Host, HostState


_MAC_RE = re.compile(r"([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}")


def ping(host: str, timeout_ms: int = 800) -> bool:
    flag = "-n" if platform.system().lower() == "windows" else "-c"
    wait = "-w" if platform.system().lower() == "windows" else "-W"
    value = str(timeout_ms) if platform.system().lower() == "windows" else str(max(1, timeout_ms // 1000))
    command = ["ping", flag, "1", wait, value, host]
    try:
        result = subprocess.run(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=max(2, timeout_ms // 1000 + 2),
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def mac_address(host: str) -> str:
    if platform.system().lower() != "windows":
        try:
            with open("/proc/net/arp", encoding="utf-8") as handle:
                for line in handle.readlines()[1:]:
                    parts = line.split()
                    if len(parts) >= 4 and parts[0] == host and parts[3] != "00:00:00:00:00:00":
                        return parts[3].upper()
        except OSError:
            pass
        return ""
    try:
        result = subprocess.run(
            ["arp", "-a", host],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        match = _MAC_RE.search(result.stdout or "")
        if match:
            return match.group(0).replace("-", ":").upper()
    except (OSError, subprocess.SubprocessError):
        pass
    return ""


def resolve(host: str) -> str:
    try:
        return socket.gethostbyname(host)
    except socket.gaierror:
        return host


def sweep(
    targets: Iterable[str],
    workers: int = 20,
    resolve_mac: bool = True,
    known_macs: dict[str, str] | None = None,
) -> list[Host]:
    known_macs = known_macs or {}
    hosts = [Host(address=target) for target in targets]
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = {pool.submit(ping, host.address): host for host in hosts}
        for future in as_completed(futures):
            host = futures[future]
            try:
                host.state = HostState.ONLINE if future.result() else HostState.OFFLINE
            except Exception:
                host.state = HostState.OFFLINE
        online = [host for host in hosts if host.state == HostState.ONLINE]
        if resolve_mac and online:
            mac_futures = {pool.submit(mac_address, host.address): host for host in online}
            for future in as_completed(mac_futures):
                host = mac_futures[future]
                try:
                    host.mac = future.result() or known_macs.get(host.address, "")
                except Exception:
                    host.mac = known_macs.get(host.address, "")
    for host in hosts:
        if not host.mac:
            host.mac = known_macs.get(host.address, "")
        if host.state == HostState.UNKNOWN:
            host.state = HostState.OFFLINE
    return hosts


def send_wake_on_lan(mac: str, broadcast: str = "255.255.255.255", port: int = 9) -> bool:
    try:
        hex_mac = mac.replace(":", "").replace("-", "")
        if len(hex_mac) != 12:
            return False
        payload = b"\xff" * 6 + bytes.fromhex(hex_mac) * 16
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.sendto(payload, (broadcast, port))
        return True
    except (ValueError, OSError):
        return False


def broadcast_for(subnet: str) -> str:
    try:
        network = ipaddress.ip_network(f"{subnet.rstrip('.')}0/24", strict=False)
        return str(network.broadcast_address)
    except ValueError:
        return "255.255.255.255"
