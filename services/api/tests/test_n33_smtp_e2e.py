"""E2E password reset over a real isolated loopback SMTP sink (no token/URL logged)."""

from __future__ import annotations

import json
import os
import re
import socket
import threading
from email import message_from_string
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient


class _LoopbackSMTPServer:
    """Minimal real TCP SMTP sink bound strictly to 127.0.0.1."""

    def __init__(self) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(5)
        self.port = self.sock.getsockname()[1]
        self.messages: list[dict] = []
        self._stop = False
        self._thread = threading.Thread(target=self._serve, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def close(self) -> None:
        self._stop = True
        try:
            self.sock.close()
        except OSError:
            pass
        self._thread.join(timeout=2.0)

    def _serve(self) -> None:
        while not self._stop:
            try:
                conn, _addr = self.sock.accept()
            except OSError:
                break
            self._handle(conn)

    def _handle(self, conn: socket.socket) -> None:
        with conn:
            conn.sendall(b"220 127.0.0.1 ESMTP sink\r\n")
            mail_from = ""
            rcpt_tos: list[str] = []
            buf = b""
            in_data = False
            data_lines: list[bytes] = []
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                buf += chunk
                while b"\r\n" in buf:
                    line, buf = buf.split(b"\r\n", 1)
                    if in_data:
                        if line == b".":
                            in_data = False
                            raw = b"\r\n".join(data_lines).decode("utf-8", errors="replace")
                            self.messages.append({
                                "mail_from": mail_from,
                                "rcpt_tos": list(rcpt_tos),
                                "raw": raw,
                            })
                            data_lines = []
                            conn.sendall(b"250 OK queued\r\n")
                        else:
                            if line.startswith(b".."):
                                line = line[1:]
                            data_lines.append(line)
                    else:
                        cmd = line.decode("utf-8", errors="replace")
                        up = cmd.upper()
                        if up.startswith(("EHLO", "HELO")):
                            conn.sendall(b"250 127.0.0.1\r\n")
                        elif up.startswith("MAIL FROM:"):
                            mail_from = cmd.split(":", 1)[1].strip()
                            conn.sendall(b"250 OK\r\n")
                        elif up.startswith("RCPT TO:"):
                            rcpt_tos.append(cmd.split(":", 1)[1].strip())
                            conn.sendall(b"250 OK\r\n")
                        elif up == "DATA":
                            in_data = True
                            conn.sendall(b"354 End data with <CR><LF>.<CR><LF>\r\n")
                        elif up == "QUIT":
                            conn.sendall(b"221 Bye\r\n")
                            return
                        else:
                            conn.sendall(b"250 OK\r\n")


def _extract_token_from_email(raw: str) -> tuple[str, str]:
    msg = message_from_string(raw)
    subject = msg.get("Subject", "")
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                body = part.get_payload(decode=True).decode("utf-8", errors="replace")
                break
    else:
        body = msg.get_payload(decode=True).decode("utf-8", errors="replace")
    m = re.search(r"https?://\S+/reset-password\?token=[^\s<>\"']+", body)
    assert m, "No reset URL found in SMTP email body"
    token = parse_qs(urlparse(m.group(0)).query)["token"][0]
    return subject, token


def test_n33_password_reset_over_real_smtp_sink(monkeypatch, tmp_path: Path) -> None:
    sink = _LoopbackSMTPServer()
    sink.start()
    try:
        monkeypatch.setenv("EMAIL_TRANSPORT", "smtp")
        monkeypatch.setenv("SMTP_HOST", "127.0.0.1")
        monkeypatch.setenv("SMTP_PORT", str(sink.port))
        monkeypatch.setenv("AUTH_DATA_DIR", str(tmp_path / "auth"))
        monkeypatch.setenv("PUBLIC_APP_URL", "http://127.0.0.1:3000")
        monkeypatch.setenv("PASSWORD_RESET_EXPIRE_MINUTES", "30")
        monkeypatch.delenv("RESEND_API_KEY", raising=False)
        monkeypatch.delenv("SENDGRID_API_KEY", raising=False)

        from app.auth.store import reset_auth_db
        from app.auth import recovery
        from app.main import create_app
        from datetime import datetime, timedelta, timezone

        reset_auth_db()
        app = create_app()
        client = TestClient(app)

        # Register synthetic user
        reg = client.post(
            "/auth/register",
            json={"email": "n33.sintetico@nexova.example", "password": "OldPassword123!"},
        )
        assert reg.status_code == 201, reg.text

        # Existing & unknown forgot-password MUST match exactly
        f_known = client.post("/auth/forgot-password", json={"email": "n33.sintetico@nexova.example"})
        f_unknown = client.post("/auth/forgot-password", json={"email": "no.existe@nexova.example"})
        assert f_known.status_code == f_unknown.status_code == 200
        assert f_known.json() == f_unknown.json()

        # Exactly 1 SMTP email received via real TCP
        assert len(sink.messages) == 1, f"Esperado 1 correo SMTP, recibidos {len(sink.messages)}"
        subject, token = _extract_token_from_email(sink.messages[0]["raw"])

        # Reset password with dynamic token
        r_reset = client.post(
            "/auth/reset-password",
            json={"token": token, "new_password": "NewPassword456!"},
        )
        assert r_reset.status_code == 200, r_reset.text

        # New password works, old fails
        l_new = client.post("/auth/login", json={"email": "n33.sintetico@nexova.example", "password": "NewPassword456!"})
        l_old = client.post("/auth/login", json={"email": "n33.sintetico@nexova.example", "password": "OldPassword123!"})
        assert l_new.status_code == 200
        assert l_old.status_code == 401

        # Token reuse rejected
        r_reuse = client.post(
            "/auth/reset-password",
            json={"token": token, "new_password": "ThirdPassword789!"},
        )
        assert r_reuse.status_code in (400, 401)

        # Fresh token expired via clock -> rejected
        f_exp = client.post("/auth/forgot-password", json={"email": "n33.sintetico@nexova.example"})
        assert f_exp.status_code == 200
        assert len(sink.messages) == 2
        _subj2, token2 = _extract_token_from_email(sink.messages[1]["raw"])
        monkeypatch.setattr(recovery, "_now", lambda: datetime.now(timezone.utc) + timedelta(minutes=60))
        r_exp = client.post(
            "/auth/reset-password",
            json={"token": token2, "new_password": "ExpiredPassword999!"},
        )
        assert r_exp.status_code in (400, 401)

        out_dir = Path(os.environ.get("R3_S4_EVIDENCE_DIR", "docs/evidence/r3-s4"))
        out_dir.mkdir(parents=True, exist_ok=True)
        receipt = {
            "block": "A1_N33",
            "transport": "smtp_loopback_127.0.0.1",
            "register_status": reg.status_code,
            "forgot_known_status": f_known.status_code,
            "forgot_unknown_status": f_unknown.status_code,
            "forgot_identical_body": f_known.json() == f_unknown.json(),
            "smtp_emails_after_first_pair": 1,
            "smtp_subject": subject,
            "smtp_mail_from": sink.messages[0]["mail_from"],
            "smtp_rcpt_tos": sink.messages[0]["rcpt_tos"],
            "reset_status": r_reset.status_code,
            "login_new_status": l_new.status_code,
            "login_old_status": l_old.status_code,
            "reuse_rejected_status": r_reuse.status_code,
            "expired_rejected_status": r_exp.status_code,
            "secrets_or_tokens_logged": False,
        }
        (out_dir / "A1_N33_smtp_e2e.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    finally:
        sink.close()
