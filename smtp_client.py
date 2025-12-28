import os
import smtplib
from typing import Tuple, Optional

def _parse_host_and_port() -> Tuple[str, int]:
    host_val = os.getenv("SMTP_HOST", "").strip()
    port_val = os.getenv("SMTP_PORT", "").strip()

    # If SMTP_HOST contains host:port, split it
    if host_val and ":" in host_val:
        host, port_s = host_val.rsplit(":", 1)
        try:
            return host.strip(), int(port_s)
        except ValueError:
            pass

    # If host only provided, use SMTP_PORT or default 587
    host = host_val or os.getenv("SMTP_HOST", "") or "localhost"
    try:
        port = int(port_val) if port_val else 587
    except ValueError:
        port = 587
    return host, port

def create_smtp_connection(timeout: float = 10.0, require_starttls: bool = True) -> smtplib.SMTP:
    host, port = _parse_host_and_port()

    # Fail fast if accidentally pointing to localhost in production runs
    if host in ("localhost", "127.0.0.1") and os.getenv("SMTP_HOST"):
        # if user explicitly set SMTP_HOST to localhost this is allowed;
        # otherwise it indicates fallback to default — we still proceed but raise a clear warning.
        # Replace print with your logger if available.
        print(f"WARNING: connecting to SMTP host {host}:{port}")

    conn = smtplib.SMTP(host, port, timeout=timeout)
    conn.set_debuglevel(int(os.getenv("SMTP_DEBUG", "0")))

    # Try STARTTLS for typical submission ports (587)
    try:
        if require_starttls:
            conn.ehlo()
            if port == 587:
                conn.starttls()
                conn.ehlo()
    except Exception:
        # if TLS fails, close and re-raise to avoid leaking sockets
        conn.quit()
        raise

    # Login if credentials provided
    user = os.getenv("SMTP_USER")
    pwd = os.getenv("SMTP_PASS")
    if user:
        conn.login(user, pwd)
    return conn