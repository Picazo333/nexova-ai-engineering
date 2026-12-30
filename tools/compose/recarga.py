"""N34. Reversible reload check, only in a disposable development checkout."""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
from pathlib import Path
import subprocess
import sys
import time
import uuid


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def containers():
    return sorted(subprocess.check_output([
        "docker", "compose", "-p", "nexova-n34-revision", "-f", "docker-compose.yml",
        "ps", "-q", "uis", "services"
    ], text=True).splitlines())


def wait(port, route, marker, expected):
    deadline = time.monotonic() + 100
    while time.monotonic() < deadline:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=12)
        try:
            conn.request("GET", route, headers={"Cache-Control": "no-cache"})
            res = conn.getresponse()
            data = res.read()
            if res.status == 200 and data and (marker in data) == expected:
                if port != 8000 or json.loads(data).get("status") == "ok":
                    return
        except (OSError, http.client.HTTPException):
            pass
        finally:
            conn.close()
        time.sleep(1)
    raise RuntimeError(f"El cambio esperado no apareció en {port}, fase {expected}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--copia-desechable", action="store_true", required=True)
    parser.parse_args()
    initial = containers()
    if len(initial) != 2 or git("status", "--porcelain"):
        raise SystemExit("Se requiere un checkout limpio y el stack de prueba iniciado")
    result = {"sha": git("rev-parse", "HEAD"), "checks": []}
    for filename, port, route in [
        ("uis/portal/app/layout.tsx", 3000, "/login"),
        ("uis/backoffice/app/layout.tsx", 3001, "/"),
        ("services/api/app/main.py", 8000, "/health"),
    ]:
        path = Path(filename)
        marker = ("n34-" + uuid.uuid4().hex).encode()
        if port == 8000:
            needle = b'return JSONResponse({"status": "ok"})'
            insertion = b'return JSONResponse({"status": "ok", "reload": "' + marker + b'"})'
        else:
            needle = b'<html lang="es">'
            insertion = b'<html lang="es" data-reload="' + marker + b'">'
        old = path.read_bytes()
        if old.count(needle) != 1 or path.is_symlink():
            raise RuntimeError(f"Revisar punto de prueba en {path}")
        changed = old.replace(needle, insertion)
        wait(port, route, marker, False)
        if path.read_bytes() != old:
            raise RuntimeError("Se detectó un cambio ajeno antes de la prueba")
        try:
            path.write_bytes(changed)
            wait(port, route, marker, True)
        finally:
            if path.read_bytes() != changed:
                raise RuntimeError(f"Cambio concurrente en {path}. Se conserva para revisión")
            path.write_bytes(old)
        wait(port, route, marker, False)
        if old != path.read_bytes() or initial != containers():
            raise RuntimeError("La restauración o la continuidad del contenedor no se verificó")
        result["checks"].append(dict(port=port, path=filename, before_sha256=hashlib.sha256(old).hexdigest(),
                                     marker_observed=True, marker_removed=True, same_containers=True))
        print(f"Reload {port} OK", file=sys.stderr)
    if git("status", "--porcelain"):
        raise RuntimeError("Árbol sucio al finalizar")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
