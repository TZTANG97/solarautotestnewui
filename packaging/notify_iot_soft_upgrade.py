# -*- coding: utf-8 -*-
"""OSS 通道上传成功后，把这次发版登记到 IOT 软件升级管理。

发版机环境变量：
  SOLAR_CHANNEL_SYNC_TOKEN  与 IOT 服务器同名配置一致；未设置则只打印警告
  SOLAR_IOT_BASE_URL        默认 https://www.laidecloud.com/nss
  SOLAR_IOT_NOTIFY_STRICT   设为 1 时，登记失败让上传脚本以失败退出
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path


def notify_iot_soft_upgrade(channel_dir: Path, public_base: str = "") -> None:
    token = (os.environ.get("SOLAR_CHANNEL_SYNC_TOKEN") or "").strip()
    if not token:
        print("[WARN] 未设置 SOLAR_CHANNEL_SYNC_TOKEN，软件升级管理未登记这次发版", flush=True)
        return

    latest_path = Path(channel_dir) / "latest.json"
    manifest = json.loads(latest_path.read_text(encoding="utf-8"))
    payload = {
        "version": manifest.get("version") or "",
        "zip_url": manifest.get("zip_url") or "",
        "zip_name": manifest.get("zip_name") or "",
        "stable_zip_url": manifest.get("stable_zip_url") or "",
        "built": manifest.get("built") or "",
        "size_mb": manifest.get("size_mb"),
        "update_mode": manifest.get("update_mode") or "",
        "channel": (public_base or manifest.get("zip_base_url") or "").rstrip("/"),
        "notes": manifest.get("notes") or "",
    }
    base = (os.environ.get("SOLAR_IOT_BASE_URL") or "https://www.laidecloud.com/nss").rstrip("/")
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        base + "/api/soft-upgrade/solar-oss-release",
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Solar-Channel-Token": token,
        },
        method="POST",
    )
    strict = (os.environ.get("SOLAR_IOT_NOTIFY_STRICT") or "").strip() == "1"
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        print("[WARN] 软件升级管理登记失败 HTTP {0}: {1}".format(exc.code, detail[:300]), flush=True)
        if strict:
            raise
        return
    except Exception as exc:
        print("[WARN] 软件升级管理登记失败: {0}".format(exc), flush=True)
        if strict:
            raise
        return
    print("[OK] 已登记到 IOT 软件升级管理 {0}".format(raw[:240]), flush=True)
