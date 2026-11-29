"""
Tests for Cloudflare Quick Tunnel support (`*.trycloudflare.com`) in pydataui.tunnel.
"""
import io
import os
import tarfile
from unittest.mock import MagicMock, patch
from pydataui import tunnel as pdu_tunnel
from pydataui.tunnel import TunnelManager, _resolve_cloudflared_asset, ensure_cloudflared


def test_cloudflared_asset_resolution_and_host_normalization():
    asset = _resolve_cloudflared_asset()
    assert asset is not None
    filename, is_tgz = asset
    assert "cloudflared-" in filename
    assert isinstance(is_tgz, bool)

    assert TunnelManager._normalize_target_host(None) == "127.0.0.1"
    assert TunnelManager._normalize_target_host("0.0.0.0") == "127.0.0.1"
    assert TunnelManager._normalize_target_host("localhost") == "127.0.0.1"
    assert TunnelManager._normalize_target_host("127.0.0.1") == "127.0.0.1"


def test_tunnel_manager_cloudflare_first_priority():
    tm = TunnelManager(port=8123, host="0.0.0.0")

    fake_proc = MagicMock()
    fake_proc.poll.return_value = None
    fake_proc.stdout = io.StringIO(
        "INF +------------------------------------------------------------------+\n"
        "INF |  Your quick Tunnel has been created! Visit it at:                |\n"
        "INF |  https://pydataui-fast-demo.trycloudflare.com                    |\n"
        "INF +------------------------------------------------------------------+\n"
    )

    with patch.object(pdu_tunnel, "ensure_cloudflared", return_value="/tmp/fake-cloudflared"), \
         patch.object(pdu_tunnel.subprocess, "Popen", return_value=fake_proc) as popen_mock:
        url = tm.create_tunnel(port=8123, host="0.0.0.0")

    assert url == "https://pydataui-fast-demo.trycloudflare.com"
    assert tm._provider_name == "cloudflared"
    launched_cmd = popen_mock.call_args[0][0]
    assert launched_cmd[:4] == ["/tmp/fake-cloudflared", "tunnel", "--url", "http://127.0.0.1:8123"]
    tm.stop_tunnel()
    assert tm.public_url is None


def test_ensure_cloudflared_auto_installs_tgz_and_caches(tmp_path):
    tgz_buf = io.BytesIO()
    payload = b"#!/bin/sh\necho cloudflared-mock\n"
    with tarfile.open(fileobj=tgz_buf, mode="w:gz") as tf:
        info = tarfile.TarInfo(name="cloudflared")
        info.size = len(payload)
        tf.addfile(info, io.BytesIO(payload))
    tgz_bytes = tgz_buf.getvalue()

    fake_resp = MagicMock()
    fake_resp.content = tgz_bytes
    fake_resp.raise_for_status = MagicMock()
    fake_client = MagicMock()
    fake_client.__enter__.return_value = fake_client
    fake_client.get.return_value = fake_resp

    with patch.object(pdu_tunnel, "_CLOUDFLARED_CACHE_DIR", tmp_path), \
         patch.object(pdu_tunnel.shutil, "which", return_value=None), \
         patch.object(pdu_tunnel, "_resolve_cloudflared_asset", return_value=("cloudflared-darwin-amd64.tgz", True)), \
         patch("pathlib.Path.is_file", return_value=False), \
         patch("httpx.Client", return_value=fake_client):
        bin_path = ensure_cloudflared(auto_install=True)

    assert bin_path == str(tmp_path / "cloudflared")
    # Verify actual file created on tmp_path using os.path.isfile (since Path.is_file was patched above)
    assert os.path.isfile(bin_path)
    with open(bin_path, "rb") as f:
        assert f.read() == payload
