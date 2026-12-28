#!/usr/bin/env python3
"""RichLinux portal agent.

Dijalankan di GitHub Actions runner SETELAH desktop Cinnamon siap. Tugasnya:

1. Mengambil PIN sesi dari backend portal (HMAC).
2. Membuat keypair ECDH P-256 sementara dan mengirim public key ke backend.
3. Melakukan polling perintah ``start-host`` yang dienkripsi E2E oleh browser
   pengguna (AES-256-GCM, kunci dari ECDH + HKDF-SHA256).
4. Menjalankan registrasi Chrome Remote Desktop sebagai user ``runner``.
5. Melaporkan hasil (registering / auth_success / auth_error / auth_timeout).

Agent ini TIDAK membuka port, TIDAK membuat tunnel, dan TIDAK pernah mencetak
perintah, PIN, ciphertext, atau kunci apa pun ke log.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

try:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
except ImportError as exc:  # pragma: no cover - tergantung paket sistem
    sys.stderr.write(
        "[portal] modul python3-cryptography tidak tersedia; "
        "pasang paket python3-cryptography terlebih dahulu.\n"
    )
    raise SystemExit(2) from exc

# ---------------------------------------------------------------------------
# Protokol E2E (harus sama dengan lib/client-crypto.ts di repo crd-web)
# ---------------------------------------------------------------------------
E2E_VERSION = 1
E2E_INFO = b"richlinux-crd-e2e-v1"
PUBLIC_KEY_BYTES = 65  # uncompressed point P-256: 0x04 || X || Y
SALT_BYTES = 16
IV_BYTES = 12
TAG_BYTES = 16

# ---------------------------------------------------------------------------
# Validasi perintah start-host (port dari scripts/crd-web-auth.py)
# ---------------------------------------------------------------------------
MAX_COMMAND_BYTES = 4096
FORBIDDEN = ("$(", "`", ";", "&", "|", ">", "<", "\\", "\n", "\r")
START_HOST = "/opt/google/chrome-remote-desktop/start-host"
REDIRECT_URL = "https://remotedesktop.google.com/_/oauthredirect"
CODE_RE = re.compile(r'--code=(?:"([^"]+)"|\'([^\']+)\'|(\S+))')
SAFE_CODE = re.compile(r"^[A-Za-z0-9._~+/%=:-]{8,2048}$")
PIN_RE = re.compile(r"^[0-9]{6,12}$")
DEFAULT_AUTH_WINDOW_SECONDS = 900
HTTP_TIMEOUT = 20


class PortalError(RuntimeError):
    """Kesalahan umum agent (pesan aman untuk log)."""


class PortalNetworkError(PortalError):
    """Gangguan jaringan / 5xx yang boleh di-retry."""


def normalize_command(raw: str) -> tuple[str | None, str | None]:
    """Validasi perintah lalu bangun ulang bentuk kanonik yang aman.

    Hanya nilai ``--code`` yang diambil dari input; path binary dan URL
    redirect selalu konstanta. Mengembalikan ``(command, None)`` atau
    ``(None, pesan_error)``.
    """
    command = raw.replace("\r", "").strip()

    if not command:
        return None, "Perintah masih kosong."
    if len(command.encode("utf-8")) > MAX_COMMAND_BYTES:
        return None, "Perintah terlalu panjang (maksimal 4096 byte)."
    if "\n" in command or "\r" in command:
        return None, "Perintah harus satu baris."
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in command):
        return None, "Perintah mengandung karakter kontrol."
    if not (
        command.startswith(START_HOST)
        or command.startswith(f"DISPLAY= {START_HOST}")
        or command.startswith("DISPLAY=")
    ):
        return None, (
            "Format tidak dikenali. Salin SELURUH perintah Debian Linux dari "
            "halaman headless Chrome Remote Desktop."
        )

    # Buang --name=... sebelum memeriksa metakarakter: nama device ditentukan
    # workflow, bukan pengguna.
    scan = re.sub(r'--name=(?:"[^"]*"|\S+)', "", command).strip()

    for bad in (*FORBIDDEN, "#"):
        if bad in scan:
            return None, f"Perintah mengandung karakter yang tidak diizinkan: {bad!r}"

    if START_HOST not in scan:
        return None, "Perintah tidak mengandung 'start-host'."

    match = CODE_RE.search(scan)
    if not match:
        return None, "Perintah tidak mengandung '--code=' yang valid."
    code = next((group for group in match.groups() if group), "")
    if not SAFE_CODE.fullmatch(code):
        return None, "Nilai --code tidak valid (karakter atau panjang tidak sesuai)."

    for redirect in re.findall(
        r'--redirect-url=(?:"([^"]*)"|\'([^\']*)\'|(\S+))', scan
    ):
        # Grup yang tidak ikut cocok bernilai "" (bukan None); ambil yang terisi.
        value = next((group for group in redirect if group), "")
        if value != REDIRECT_URL:
            return None, "Nilai --redirect-url tidak sesuai halaman headless Google."

    rest = scan.replace(START_HOST, "", 1)
    rest = re.sub(r'--code=(?:"[^"]*"|\'[^\']*\'|\S+)', "", rest)
    rest = re.sub(r'--redirect-url=(?:"[^"]*"|\'[^\']*\'|\S+)', "", rest)
    rest = re.sub(r"^DISPLAY=\s*", "", rest.strip())
    if rest:
        return None, "Perintah mengandung argumen yang tidak dikenal."

    return (
        f'DISPLAY= {START_HOST} --code="{code}" --redirect-url="{REDIRECT_URL}"',
        None,
    )


# ---------------------------------------------------------------------------
# Kriptografi E2E
# ---------------------------------------------------------------------------
def generate_keypair() -> tuple[ec.EllipticCurvePrivateKey, str]:
    """Buat keypair ECDH P-256; kembalikan (private_key, public_key_b64)."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_bytes = private_key.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return private_key, base64.b64encode(public_bytes).decode("ascii")


def _b64decode_strict(value: Any, field: str) -> bytes:
    if not isinstance(value, str) or not value or len(value) > 16384:
        raise ValueError(f"field {field} tidak valid")
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError(f"field {field} bukan base64 valid") from exc


def decrypt_payload(payload: object, private_key: ec.EllipticCurvePrivateKey) -> str:
    """Dekripsi payload WebCrypto (ECDH P-256 + HKDF-SHA256 + AES-256-GCM)."""
    if not isinstance(payload, dict) or payload.get("v") != E2E_VERSION:
        raise ValueError("versi payload tidak dikenal")
    epk = _b64decode_strict(payload.get("epk"), "epk")
    salt = _b64decode_strict(payload.get("salt"), "salt")
    iv = _b64decode_strict(payload.get("iv"), "iv")
    ciphertext = _b64decode_strict(payload.get("ct"), "ct")
    if len(epk) != PUBLIC_KEY_BYTES:
        raise ValueError("panjang ephemeral public key tidak sesuai")
    if len(salt) != SALT_BYTES:
        raise ValueError("panjang salt tidak sesuai")
    if len(iv) != IV_BYTES:
        raise ValueError("panjang iv tidak sesuai")
    if len(ciphertext) < TAG_BYTES or len(ciphertext) > MAX_COMMAND_BYTES * 2 + TAG_BYTES:
        raise ValueError("panjang ciphertext tidak sesuai")
    try:
        peer_public = ec.EllipticCurvePublicKey.from_encoded_point(
            ec.SECP256R1(), epk
        )
        shared = private_key.exchange(ec.ECDH(), peer_public)
    except ValueError as exc:
        raise ValueError("ephemeral public key tidak valid") from exc
    key = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        info=E2E_INFO,
    ).derive(shared)
    try:
        plaintext = AESGCM(key).decrypt(iv, ciphertext, E2E_INFO)
    except Exception as exc:  # InvalidTag dari cryptography
        raise ValueError("gagal mendekripsi payload") from exc
    if len(plaintext) > MAX_COMMAND_BYTES:
        raise ValueError("perintah terlalu panjang")
    return plaintext.decode("utf-8")


# ---------------------------------------------------------------------------
# Klien backend portal
# ---------------------------------------------------------------------------
class PortalClient:
    """Klien HTTPS dengan tanda tangan HMAC-SHA256.

    Kanonik yang ditandatangani: ``{timestamp}\\n{METHOD}\\n{path}\\n{sha256(body)}``
    (hex). Header: ``X-CRD-Timestamp`` dan ``X-CRD-Signature``.
    """

    def __init__(self, base_url: str, secret: str, session_id: str) -> None:
        self.base_url = base_url.rstrip("/")
        self._secret = secret.encode("utf-8")
        self.session_id = session_id
        self.base_path = f"/api/internal/sessions/{urllib.parse.quote(session_id)}"

    def _sign(self, method: str, path: str, body: bytes, timestamp: str) -> str:
        digest = hashlib.sha256(body).hexdigest()
        canonical = f"{timestamp}\n{method}\n{path}\n{digest}".encode("utf-8")
        return hmac.new(self._secret, canonical, hashlib.sha256).hexdigest()

    def request(
        self,
        method: str,
        suffix: str,
        payload: dict[str, Any] | None = None,
        *,
        allow_no_content: bool = False,
    ) -> tuple[int, Any]:
        path = self.base_path + suffix
        url = self.base_url + path
        method = method.upper()
        body = b""
        if payload is not None:
            body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        timestamp = str(int(time.time()))
        headers = {
            "Accept": "application/json",
            "User-Agent": "richlinux-portal-agent/1",
            "X-CRD-Timestamp": timestamp,
            "X-CRD-Signature": self._sign(method, path, body, timestamp),
        }
        if payload is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=body if payload is not None else None, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:
                raw = response.read()
                status = response.status
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            status = exc.code
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise PortalNetworkError(f"jaringan error: {type(exc).__name__}") from exc

        if status == 204 and allow_no_content:
            return status, None
        parsed: Any = None
        if raw:
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                parsed = None
        if status >= 500:
            raise PortalNetworkError(f"backend HTTP {status}")
        return status, parsed

    def retry_request(
        self,
        method: str,
        suffix: str,
        payload: dict[str, Any] | None = None,
        *,
        attempts: int = 6,
        allow_no_content: bool = False,
    ) -> tuple[int, Any]:
        last_error: PortalNetworkError | None = None
        for attempt in range(attempts):
            try:
                return self.request(
                    method, suffix, payload, allow_no_content=allow_no_content
                )
            except PortalNetworkError as exc:
                last_error = exc
                time.sleep(min(2 + attempt * 2, 10))
        raise PortalNetworkError(str(last_error) if last_error else "jaringan error")


def _log(message: str) -> None:
    print(f"[portal] {message}", flush=True)


def _code_from_response(status: int, payload: Any) -> str:
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            code = error.get("code")
            if isinstance(code, str) and re.fullmatch(r"[A-Za-z0-9_]{1,40}", code):
                return code
    return f"http_{status}"


def _ensure_service_active() -> None:
    """Pastikan chrome-remote-desktop@runner aktif setelah registrasi."""
    for cmd in (
        ["sudo", "systemctl", "enable", "chrome-remote-desktop@runner"],
        ["sudo", "systemctl", "start", "chrome-remote-desktop@runner"],
    ):
        subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=30, check=False)
    time.sleep(2)
    proc = subprocess.run(
        ["systemctl", "is-active", "--quiet", "chrome-remote-desktop@runner"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        timeout=15, check=False,
    )
    if proc.returncode == 0:
        _log("service chrome-remote-desktop@runner aktif")
    else:
        _log("service chrome-remote-desktop@runner belum aktif (akan autostart saat connect)")


def register_command(command: str, pin: str) -> bool:
    """Jalankan perintah start-host kanonik sebagai user runner (retry 3x)."""
    if not PIN_RE.fullmatch(pin) or not re.fullmatch(
        r'^DISPLAY= /opt/google/chrome-remote-desktop/start-host '
        r'--code="[A-Za-z0-9._~+/%=:-]{8,2048}" '
        r'--redirect-url="https://remotedesktop.google.com/_/oauthredirect"$',
        command,
    ):
        return False

    full = f'{command} --name="cinnamon" --pin="{pin}"'
    for attempt in (1, 2, 3):
        _log(f"registrasi Chrome Remote Desktop (percobaan {attempt}/3)")
        try:
            proc = subprocess.run(
                ["sudo", "-u", "runner", "env", f"CRD_PIN={pin}", "bash", "-c", full],
                cwd="/home/runner",
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=120,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            proc = None
        if proc is not None and proc.returncode == 0:
            _ensure_service_active()
            return True
        if attempt < 3:
            time.sleep(attempt * 5)
    return False


class PortalAgent:
    def __init__(self, client: PortalClient, poll_interval: float = 3.0) -> None:
        self.client = client
        self.poll_interval = poll_interval
        self.pin = ""
        self.private_key: ec.EllipticCurvePrivateKey | None = None
        self.auth_window = DEFAULT_AUTH_WINDOW_SECONDS

    def _fetch_config(self) -> None:
        last = "tidak diketahui"
        for attempt in range(20):
            try:
                status, payload = self.client.request("GET", "/config")
            except PortalNetworkError as exc:
                last = str(exc)
                time.sleep(3)
                continue
            if status == 200 and isinstance(payload, dict):
                pin = payload.get("pin")
                window = payload.get("authWindowSeconds", DEFAULT_AUTH_WINDOW_SECONDS)
                if (
                    isinstance(pin, str)
                    and PIN_RE.fullmatch(pin)
                    and pin != "123456"
                    and isinstance(window, int)
                    and 60 <= window <= 3600
                ):
                    self.pin = pin
                    self.auth_window = window
                    return
                raise PortalError("konfigurasi sesi dari backend tidak valid")
            last = f"HTTP {status} ({_code_from_response(status, payload)})"
            if status in (401, 403):
                break
            time.sleep(3)
        raise PortalError(f"gagal mengambil konfigurasi sesi: {last}")

    def _announce_ready(self) -> float:
        assert self.private_key is not None
        public_b64 = base64.b64encode(
            self.private_key.public_key().public_bytes(
                serialization.Encoding.X962,
                serialization.PublicFormat.UncompressedPoint,
            )
        ).decode("ascii")
        status, payload = self.client.retry_request(
            "POST", "/ready", {"publicKey": public_b64}
        )
        if status != 200 or not isinstance(payload, dict):
            raise PortalError(
                f"backend menolak ready: HTTP {status} ({_code_from_response(status, payload)})"
            )
        window = payload.get("authWindowSeconds", self.auth_window)
        if isinstance(window, int) and 60 <= window <= 3600:
            self.auth_window = window
        return time.time() + self.auth_window

    def _post_event(self, event: dict[str, Any], *, attempts: int = 8) -> Any:
        status, payload = self.client.retry_request("POST", "/event", event, attempts=attempts)
        if status != 200:
            raise PortalError(
                f"backend menolak event {event.get('type')}: HTTP {status} "
                f"({_code_from_response(status, payload)})"
            )
        return payload

    def run(self) -> int:
        self._fetch_config()
        _log("konfigurasi sesi diterima; membuat keypair E2E")
        self.private_key, _public_b64 = generate_keypair()
        deadline = self._announce_ready()
        _log(
            "desktop siap; menunggu perintah otorisasi dari website "
            f"(batas {self.auth_window // 60} menit)"
        )

        last_network_log = 0.0
        while time.time() < deadline:
            try:
                status, payload = self.client.request(
                    "GET", "/command", allow_no_content=True
                )
            except PortalNetworkError as exc:
                now = time.time()
                if now - last_network_log > 30:
                    _log("backend sementara tidak terjangkau; mencoba lagi")
                    last_network_log = now
                time.sleep(self.poll_interval)
                continue

            if status == 200 and isinstance(payload, dict):
                command_payload = payload.get("command", payload)
                raw_command = None
                try:
                    raw_command = decrypt_payload(command_payload, self.private_key)
                except (ValueError, UnicodeDecodeError):
                    self._handle_auth_error("decrypt_failed", "payload tidak bisa didekripsi")

                if raw_command is not None:
                    command, error = normalize_command(raw_command)
                    if error or command is None:
                        self._handle_auth_error("invalid_command", "format perintah tidak valid")
                    else:
                        try:
                            self._post_event({"type": "registering"})
                        except PortalError:
                            pass
                        _log("perintah diterima dari website; mendaftarkan perangkat")
                        if register_command(command, self.pin):
                            try:
                                self._post_event({"type": "auth_success"})
                            except PortalError as exc:
                                _log(f"gagal melaporkan sukses ke backend: {exc}")
                                return 1
                            _log("registrasi berhasil; desktop siap diakses")
                            return 0
                        self._handle_auth_error("registration_failed", "registrasi gagal")
            elif status == 204:
                pass
            elif status in (401, 403, 404, 410):
                # 404/410: sesi dibatalkan/kedaluwarsa di backend, tidak perlu
                # menunggu sampai batas waktu habis.
                _log(
                    f"backend menolak permintaan agent: HTTP {status} "
                    f"({_code_from_response(status, payload)})"
                )
                return 1
            else:
                time.sleep(self.poll_interval)
                continue

            time.sleep(self.poll_interval)

        try:
            self._post_event({"type": "auth_timeout"}, attempts=4)
        except PortalError:
            _log("gagal melaporkan timeout ke backend")
        _log("batas waktu otorisasi habis; sesi akan diakhiri")
        return 1

    def _handle_auth_error(self, code: str, message: str) -> None:
        _log(f"percobaan otorisasi gagal: {message}")
        try:
            payload = self._post_event({"type": "auth_error", "code": code})
        except PortalError as exc:
            _log(f"gagal melaporkan kegagalan ke backend: {exc}")
            return
        if isinstance(payload, dict) and payload.get("final") is True:
            _log("batas percobaan habis")
            raise SystemExit(1)


def main(argv: list[str] | None = None) -> int:
    _ = argv
    base_url = os.environ.get("CRD_PORTAL_URL", "").strip()
    secret = os.environ.get("CRD_PORTAL_SECRET", "")
    session_id = os.environ.get("CRD_PORTAL_SESSION_ID", "").strip()
    poll_raw = os.environ.get("CRD_PORTAL_POLL_INTERVAL", "3")
    try:
        poll_interval = max(1.0, min(10.0, float(poll_raw)))
    except ValueError:
        poll_interval = 3.0

    if not base_url.startswith("https://") and not base_url.startswith("http://127.0.0.1"):
        sys.stderr.write("[portal] CRD_PORTAL_URL wajib https:// (atau http://127.0.0.1 untuk lokal).\n")
        return 2
    if len(secret) < 24:
        sys.stderr.write("[portal] CRD_PORTAL_SECRET belum diisi (minimal 24 karakter).\n")
        return 2
    if not re.fullmatch(r"[a-f0-9]{16,40}", session_id):
        sys.stderr.write("[portal] CRD_PORTAL_SESSION_ID tidak valid.\n")
        return 2

    client = PortalClient(base_url, secret, session_id)
    agent = PortalAgent(client, poll_interval=poll_interval)
    try:
        return agent.run()
    except PortalError as exc:
        sys.stderr.write(f"[portal] gagal: {exc}\n")
        return 1
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 1


if __name__ == "__main__":
    raise SystemExit(main())
