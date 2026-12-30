"""Tell a corporate TLS problem apart from a broken feed.

On an inspected network every HTTPS response is re-signed. Palo Alto style
appliances use two different signing CAs, and which one you get is the whole
diagnosis:

    "Forward Trust CA"    the appliance validated the real server -- fine
    "Forward UnTrust CA"  the appliance could NOT validate the real server,
                          and is deliberately handing you a bad certificate

Both surface in Python as the same opaque CERTIFICATE_VERIFY_FAILED, which
sends people looking for a bug in their own code. They are completely
different problems: the first needs the CA bundle rebuilt, the second needs
the network team, and NEITHER is fixed by disabling verification.
"""
from __future__ import annotations

import socket
import ssl
from urllib.parse import urlparse

TIMEOUT = 6


class TlsStatus:
    OK = "ok"
    UNTRUSTED_UPSTREAM = "untrusted_upstream"
    UNKNOWN_ROOT = "unknown_root"
    UNREACHABLE = "unreachable"


def host_of(url: str) -> str:
    return urlparse(url).hostname or ""


def _peer_der(host: str) -> bytes | None:
    """Fetch the certificate WITHOUT verifying it, purely to read who signed
    it. Nothing is sent and no data is trusted -- this is diagnosis only."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection((host, 443), timeout=TIMEOUT) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as tls:
                return tls.getpeercert(binary_form=True)
    except OSError:
        return None


def probe(url: str, ca_bundle: str | None = None) -> tuple[str, str]:
    """(status, human explanation) for one host."""
    host = host_of(url)
    if not host:
        return TlsStatus.UNREACHABLE, "no host in URL"

    try:
        ctx = ssl.create_default_context(cafile=ca_bundle) if ca_bundle \
            else ssl.create_default_context()
        with socket.create_connection((host, 443), timeout=TIMEOUT) as sock:
            with ctx.wrap_socket(sock, server_hostname=host):
                return TlsStatus.OK, "certificate verifies"
    except ssl.SSLCertVerificationError:
        pass
    except OSError as exc:
        return TlsStatus.UNREACHABLE, f"{type(exc).__name__}: {exc}"

    der = _peer_der(host)
    if der is None:
        return TlsStatus.UNREACHABLE, "could not read the certificate"

    # The issuer CN is plain text inside the DER. A substring test is crude but
    # needs no extra dependency, and the distinction it draws is worth a lot.
    if b"UnTrust" in der or b"Untrust" in der:
        return TlsStatus.UNTRUSTED_UPSTREAM, (
            "signed by the firewall's UnTrust CA -- the appliance could not "
            "validate THIS SITE's own certificate and is flagging it on "
            "purpose. Not a bug here, and not fixable by rebuilding the "
            "bundle. Ask the network team for a decryption exception, or "
            "fetch this source through Zyte instead.")
    return TlsStatus.UNKNOWN_ROOT, (
        "signed by a root this bundle does not carry -- run "
        "scripts\\build_ca_bundle.py to pick up the current interception root")
