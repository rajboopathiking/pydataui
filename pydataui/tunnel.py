"""
PyDataUI Tunnel & Reverse Proxy Manager: Zero-config public sharing & production Nginx.
Provides Gradio-like `share=True` functionality without requiring manual accounts,
API keys, or sign-up. Uses free Cloudflare Quick Tunnels (`trycloudflare.com`) first
with automatic cross-platform `cloudflared` bootstrap, SSH fallback tunnels, and
production-ready Nginx reverse proxy templates.
"""
from __future__ import annotations

import atexit
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from pathlib import Path
from typing import List, Optional, Tuple


_CLOUDFLARED_BASE_URL = "https://github.com/cloudflare/cloudflared/releases/latest/download"
_CLOUDFLARED_CACHE_DIR = Path.home() / ".pydataui" / "bin"


def _resolve_cloudflared_asset() -> Optional[Tuple[str, bool]]:
    """Return `(release_filename, is_tgz)` for the current OS and CPU architecture."""
    plat = sys.platform.lower()
    arch = platform.machine().lower()
    is_arm64 = arch in ("arm64", "aarch64")
    is_amd64 = arch in ("x86_64", "amd64")

    if plat == "darwin":
        if is_arm64:
            return ("cloudflared-darwin-arm64.tgz", True)
        if is_amd64:
            return ("cloudflared-darwin-amd64.tgz", True)
    elif plat.startswith("linux"):
        if is_arm64:
            return ("cloudflared-linux-arm64", False)
        if is_amd64:
            return ("cloudflared-linux-amd64", False)
    elif plat.startswith("win") and is_amd64:
        return ("cloudflared-windows-amd64.exe", False)
    return None


def find_cloudflared() -> Optional[str]:
    """Locate an existing `cloudflared` executable in PATH, system locations, or PyDataUI cache."""
    found = shutil.which("cloudflared")
    if found:
        return found

    exe_name = "cloudflared.exe" if sys.platform.startswith("win") else "cloudflared"
    candidates = [
        _CLOUDFLARED_CACHE_DIR / exe_name,
        Path("/opt/homebrew/bin") / exe_name,
        Path("/usr/local/bin") / exe_name,
        Path("/usr/bin") / exe_name,
    ]
    for path in candidates:
        if path.is_file():
            return str(path)
    return None


def ensure_cloudflared(auto_install: bool = True) -> Optional[str]:
    """
    Return the path to `cloudflared`, automatically downloading the official free binary
    into `~/.pydataui/bin/` when missing and `auto_install=True`.
    """
    existing = find_cloudflared()
    if existing or not auto_install:
        return existing

    asset = _resolve_cloudflared_asset()
    if not asset:
        return None

    filename, is_tgz = asset
    url = f"{_CLOUDFLARED_BASE_URL}/{filename}"
    exe_name = "cloudflared.exe" if sys.platform.startswith("win") else "cloudflared"
    dest_path = _CLOUDFLARED_CACHE_DIR / exe_name

    try:
        _CLOUDFLARED_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        print("  [Tunnel] Setting up free Cloudflare Quick Tunnel (cloudflared)...", flush=True)

        with tempfile.TemporaryDirectory() as tmpdir:
            archive_path = Path(tmpdir) / filename
            try:
                import httpx
                with httpx.Client(follow_redirects=True, timeout=60.0) as client:
                    resp = client.get(url)
                    resp.raise_for_status()
                    archive_path.write_bytes(resp.content)
            except ImportError:
                import urllib.request
                urllib.request.urlretrieve(url, archive_path)

            extracted_path = Path(tmpdir) / exe_name
            if is_tgz:
                with tarfile.open(archive_path, "r:gz") as tf:
                    member = next((m for m in tf.getmembers() if m.name.endswith(exe_name)), None)
                    if member is None:
                        return None
                    src_f = tf.extractfile(member)
                    if src_f is None:
                        return None
                    with src_f:
                        extracted_path.write_bytes(src_f.read())
            else:
                extracted_path = archive_path

            tmp_dest = _CLOUDFLARED_CACHE_DIR / f".{exe_name}.tmp"
            shutil.copyfile(extracted_path, tmp_dest)
            if not sys.platform.startswith("win"):
                os.chmod(tmp_dest, 0o755)
            os.replace(tmp_dest, dest_path)

        print(f"  [Tunnel] Cloudflare binary ready at {dest_path}", flush=True)
        return str(dest_path)
    except Exception:
        return None


def generate_nginx_config(
    port: int = 8000,
    domain: str = "app.example.com",
    ssl: bool = False,
    ssl_cert_path: str = "/etc/letsencrypt/live/app.example.com/fullchain.pem",
    ssl_key_path: str = "/etc/letsencrypt/live/app.example.com/privkey.pem",
) -> str:
    """
    Generate a production-grade Nginx reverse proxy configuration for PyDataUI.
    Includes WebSocket / SSE support, client-side caching, streaming buffers,
    and automatic HTTPS forwarding.
    """
    ssl_block = ""
    http_redirect = ""
    listen_directive = "listen 80;"

    if ssl:
        listen_directive = "listen 443 ssl http2;"
        ssl_block = f"""
    ssl_certificate {ssl_cert_path};
    ssl_certificate_key {ssl_key_path};
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;
"""
        http_redirect = f"""
server {{
    listen 80;
    server_name {domain};
    return 301 https://$host$request_uri;
}}
"""

    return f"""# PyDataUI Production Nginx Reverse Proxy Configuration
# Place in /etc/nginx/sites-available/{domain} and symlink to /etc/nginx/sites-enabled/
{http_redirect}
server {{
    {listen_directive}
    server_name {domain};
    {ssl_block}
    # Security Headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;

    # Maximum file upload size (e.g. for FileUpload component)
    client_max_body_size 100M;

    # Static Asset Caching
    location /static/ {{
        proxy_pass http://127.0.0.1:{port}/static/;
        proxy_cache_valid 200 30d;
        access_log off;
        expires max;
    }}

    # Application & API Reverse Proxy
    location / {{
        proxy_pass http://127.0.0.1:{port};
        proxy_http_version 1.1;

        # WebSocket & Server-Sent Events (SSE) support
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";

        # Standard Proxy Headers
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Streaming & Buffering Optimization for HTMX and LLM token streams
        proxy_buffering off;
        proxy_read_timeout 300s;
        proxy_connect_timeout 75s;
    }}
}}
"""


class TunnelManager:
    """
    Manages free public internet tunnels (`share=True`) for PyDataUI apps:
    1. Cloudflare Quick Tunnels (`*.trycloudflare.com` — free, zero account, auto-installed)
    2. Reverse SSH fallbacks (`localhost.run`, `pinggy.io`, `serveo.net`)
    3. Ngrok (`pyngrok`, when explicit `auth_token` is supplied)
    """

    PROVIDERS: List[Tuple[str, List[str], str, int]] = [
        (
            "localhost.run",
            [
                "ssh",
                "-o", "StrictHostKeyChecking=no",
                "-o", "UserKnownHostsFile=/dev/null",
                "-o", "ServerAliveInterval=30",
                "-o", "ServerAliveCountMax=3",
                "-o", "ExitOnForwardFailure=yes",
                "-R", "80:{host}:{port}",
                "nokey@localhost.run",
            ],
            r"https://[a-zA-Z0-9.-]+\.lhr\.life",
            12,
        ),
        (
            "pinggy.io",
            [
                "ssh",
                "-o", "StrictHostKeyChecking=no",
                "-o", "UserKnownHostsFile=/dev/null",
                "-o", "ServerAliveInterval=30",
                "-o", "ServerAliveCountMax=3",
                "-o", "ExitOnForwardFailure=yes",
                "-p", "443",
                "-R", "0:{host}:{port}",
                "a.pinggy.io",
            ],
            r"https://[a-zA-Z0-9.-]+\.(?:free\.pinggy\.net|run\.pinggy-free\.link|a\.pinggy\.link|pinggy\.io)",
            12,
        ),
        (
            "serveo.net",
            [
                "ssh",
                "-o", "StrictHostKeyChecking=no",
                "-o", "UserKnownHostsFile=/dev/null",
                "-o", "ServerAliveInterval=30",
                "-o", "ServerAliveCountMax=3",
                "-o", "ExitOnForwardFailure=yes",
                "-R", "80:{host}:{port}",
                "serveo.net",
            ],
            r"https://[a-zA-Z0-9.-]+\.serveo\.net",
            10,
        ),
    ]

    def __init__(self, port: Optional[int] = None, host: str = "127.0.0.1"):
        self.port = port
        self.host = host
        self.process: Optional[subprocess.Popen] = None
        self.public_url: Optional[str] = None
        self._provider_name: Optional[str] = None
        self._pty_master: Optional[int] = None
        atexit.register(self.stop_tunnel)

    @staticmethod
    def _normalize_target_host(host: Optional[str]) -> str:
        # Cloudflared/SSH dialing 127.0.0.1 avoids macOS IPv6 ::1 vs IPv4 mismatches
        if not host or host in ("0.0.0.0", "::", "localhost"):
            return "127.0.0.1"
        return host

    def start(self, port: Optional[int] = None, **kwargs) -> Optional[str]:
        """Convenience method to start a tunnel."""
        return self.create_tunnel(port=port or self.port or 8000, **kwargs)

    def create_tunnel(
        self,
        port: Optional[int] = None,
        auth_token: Optional[str] = None,
        host: Optional[str] = None,
        auto_install: bool = True,
        provider: str = "auto",
    ) -> Optional[str]:
        """
        Create a live public HTTPS tunnel forwarding traffic to the local port.
        Prioritizes Cloudflare Free Quick Tunnels (`*.trycloudflare.com`), then falls back
        to ngrok (when `auth_token` is provided) or zero-config SSH tunnels.
        """
        p = port or self.port or 8000
        self.port = p
        target_host = self._normalize_target_host(host or self.host)

        # 1. Cloudflare Free Quick Tunnel (zero account required, auto-bootstrapped if needed)
        if provider in ("auto", "cloudflare"):
            cf_bin = ensure_cloudflared(auto_install=auto_install)
            if cf_bin:
                cf_cmd = [cf_bin, "tunnel", "--url", f"http://{target_host}:{p}", "--no-autoupdate"]
                cf_pattern = r"https://[a-zA-Z0-9-]+\.trycloudflare\.com"
                url = self._attempt_pipe_tunnel(cf_cmd, cf_pattern, timeout=18)
                if url:
                    self.public_url = url
                    self._provider_name = "cloudflared"
                    return self.public_url
            if provider == "cloudflare":
                return None

        # 2. Optional pyngrok if explicit auth_token provided
        if auth_token and provider in ("auto", "ngrok"):
            try:
                from pyngrok import ngrok
                ngrok.set_auth_token(auth_token)
                tunnel = ngrok.connect(p)
                self.public_url = tunnel.public_url
                self._provider_name = "ngrok"
                return self.public_url
            except Exception:
                pass
            if provider == "ngrok":
                return None

        # 3. Zero-config SSH fallback providers (localhost.run, pinggy.io, serveo.net)
        if provider in ("auto", "ssh"):
            for name, cmd_template, pattern, timeout in self.PROVIDERS:
                cmd = [
                    arg.format(port=p, host=target_host) if ("{port}" in arg or "{host}" in arg) else arg
                    for arg in cmd_template
                ]
                url = self._attempt_ssh_tunnel(name, cmd, pattern, timeout)
                if url:
                    self.public_url = url
                    self._provider_name = name
                    return self.public_url

        return None

    def _spawn_pty_drainer(self, master_fd: int) -> None:
        def _drain():
            try:
                while True:
                    time.sleep(0.25)
                    os.read(master_fd, 4096)
            except BaseException:
                pass

        t = threading.Thread(target=_drain, daemon=True)
        t.start()

    def _attempt_pipe_tunnel(self, cmd: List[str], pattern: str, timeout: int) -> Optional[str]:
        """Run a tunnel command (such as `cloudflared`) via cross-platform non-blocking PIPE."""
        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            lines: List[str] = []
            matched_url: List[str] = []
            found_event = threading.Event()

            def _reader():
                try:
                    assert proc.stdout is not None
                    for line in iter(proc.stdout.readline, ""):
                        lines.append(line)
                        m = re.search(pattern, line)
                        if m and not matched_url:
                            matched_url.append(m.group(0))
                            found_event.set()
                except Exception:
                    pass

            reader_thread = threading.Thread(target=_reader, daemon=True)
            reader_thread.start()

            if found_event.wait(timeout=timeout) and matched_url:
                self.process = proc
                return matched_url[0]

            self._kill_process(proc)
            return None
        except Exception:
            return None

    def _attempt_ssh_tunnel(self, name: str, cmd: List[str], pattern: str, timeout: int) -> Optional[str]:
        try:
            import pty
            has_pty = True
        except ImportError:
            has_pty = False

        try:
            if has_pty and os.name != "nt":
                master, slave = pty.openpty()
                try:
                    os.set_blocking(master, False)
                except Exception:
                    pass

                proc = subprocess.Popen(
                    cmd,
                    stdin=slave,
                    stdout=slave,
                    stderr=slave,
                    close_fds=True,
                )
                os.close(slave)

                start_time = time.time()
                buf = ""
                while time.time() - start_time < timeout:
                    if proc.poll() is not None:
                        break
                    try:
                        data = os.read(master, 2048).decode("utf-8", errors="ignore")
                        if data:
                            buf += data
                            m = re.search(pattern, buf)
                            if m:
                                self.process = proc
                                self._pty_master = master
                                self._spawn_pty_drainer(master)
                                return m.group(0)
                    except (BlockingIOError, OSError):
                        pass
                    time.sleep(0.1)

                self._kill_process(proc)
                try:
                    os.close(master)
                except OSError:
                    pass
                return None

            return self._attempt_pipe_tunnel(cmd, pattern, timeout)
        except Exception:
            return None

    def _kill_process(self, proc: Optional[subprocess.Popen]) -> None:
        if proc is None:
            return
        try:
            proc.kill()
            proc.wait(timeout=1)
        except BaseException:
            pass

    def stop_tunnel(self) -> None:
        """Cleanly terminate the background tunnel process."""
        try:
            if self.process:
                self._kill_process(self.process)
                self.process = None

            if getattr(self, "_pty_master", None) is not None:
                try:
                    os.close(self._pty_master)
                except BaseException:
                    pass
                self._pty_master = None

            self.public_url = None
            self._provider_name = None
        except BaseException:
            pass

    def stop(self) -> None:
        """Convenience alias for stop_tunnel."""
        self.stop_tunnel()
