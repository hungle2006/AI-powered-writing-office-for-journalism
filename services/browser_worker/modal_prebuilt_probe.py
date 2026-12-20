"""Staged no-build Modal probe. Nothing is registered or run on import."""

import re

APPS = {"modal-01": "office-browser-01", "modal-02": "office-browser-02"}
IMAGE_ID = re.compile(r"im-[A-Za-z0-9]{8,64}")
DIGEST = re.compile(r"[a-f0-9]{64}")


def make_prebuilt_probe(*, pin, gate, now_s, sdk):
    """Create private SDK definitions only, from the trusted preflight path.

    The caller still owns the durable one-shot grant and the authenticated
    workspace binding. This module never obtains credentials or deploys.
    """
    if type(pin) is not dict or type(gate) is not dict:
        raise ValueError("prebuilt_image_unverified")
    node = pin.get("nodeId")
    image_id = pin.get("imageId")
    workspace = pin.get("workspaceId")
    if (not isinstance(node, str) or node not in APPS or APPS[node] != pin.get("appName")
            or pin.get("imageMode") != "prebuilt" or pin.get("environment") != "main"
            or not isinstance(image_id, str) or not IMAGE_ID.fullmatch(image_id)
            or not isinstance(workspace, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{3,127}", workspace)
            or not isinstance(pin.get("artifactSha256"), str) or not DIGEST.fullmatch(pin["artifactSha256"])
            or gate.get("status") != "preflight_only" or gate.get("nodeId") != node
            or gate.get("imageId") != image_id or gate.get("poolId") != "modal-workspace-" + workspace
            or gate.get("environment") != pin["environment"] or gate.get("artifactSha256") != pin["artifactSha256"]
            or gate.get("crossWorkspaceFallback") is not False
            or type(now_s) is not int or type(gate.get("validUntilS")) is not int
            or not 0 < gate["validUntilS"] - now_s <= 300):
        raise ValueError("prebuilt_image_unverified")

    # from_id is the sole image path: no build, mutable tag, overlay or fallback.
    image = sdk.Image.from_id(image_id)
    app = sdk.App(APPS[node], include_source=False)

    @app.function(name="probe", image=image, serialized=True, cpu=(1.0, 1.0), memory=(1024, 1024),
                  gpu=None, min_containers=0, max_containers=1, buffer_containers=0,
                  scaledown_window=2, retries=0, timeout=30, startup_timeout=30,
                  block_network=True, restrict_modal_access=True, allow_pickle=False,
                  single_use_containers=True)
    def probe():
        # The SDK ignores Dockerfile USER. Drop identity explicitly before
        # running any browser code. The baked entry point also checks no egress.
        import os
        import signal
        import subprocess
        import sys

        uid = gid = 10001
        if os.getuid() == os.geteuid() == 0:
            identity = {"user": uid, "group": gid, "extra_groups": ()}
        elif (os.getuid() == os.geteuid() == uid and os.getgid() == os.getegid() == gid
              and set(os.getgroups()) <= {gid}):
            identity = {}
        else:
            raise RuntimeError("fixture_identity_unavailable")

        root = "/opt/office-fixture"
        try:
            with subprocess.Popen(
                [sys.executable, "-s", root + "/fixture_image_main.py"], cwd=root,
                env={"PATH": os.defpath, "HOME": "/tmp", "TMPDIR": "/tmp",
                     "PLAYWRIGHT_BROWSERS_PATH": "/ms-playwright", "PYTHONDONTWRITEBYTECODE": "1"},
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                start_new_session=True, **identity,
            ) as child:
                try:
                    result, _ = child.communicate(timeout=20)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    child.communicate(timeout=2)
                    raise RuntimeError("fixture_timeout") from None
                if (child.returncode != 0
                        or result != b'{"browser_closed":true,"fresh_context":true,"rendered":true}\n'):
                    raise RuntimeError("fixture_receipt_unverified")
        except (OSError, subprocess.SubprocessError):
            raise RuntimeError("fixture_launcher_failed") from None
        return {"schema": "office.modal-browser-receipt.v1", "node_id": node,
                "scope": "fixed_inline_fixture", "rendered": True, "fresh_context": True,
                "browser_closed": True}

    return app, probe
