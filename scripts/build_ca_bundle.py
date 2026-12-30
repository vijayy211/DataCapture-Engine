"""Rebuild corp-ca-bundle.pem from the Windows certificate store.

WHY THIS EXISTS
---------------
Python does not read the Windows certificate store. On a corporate network
that inspects TLS, every HTTPS call is re-signed by an interception appliance
whose root IS trusted by Windows and is NOT in certifi -- so requests fails
with CERTIFICATE_VERIFY_FAILED while a browser on the same machine is fine.

Hand-picking that one root works until the appliance is replaced. On
2026-12-22 this project's feeds all broke because the interception root
changed from "Zscaler Root CA" to "83473833386473938767 Root CA" (a Palo Alto
style Forward Trust CA). Nothing in the code was wrong.

So: take EVERY root and intermediate Windows trusts, add certifi's public
roots, and write one bundle. Re-running this is the fix for any future change.

    python scripts\build_ca_bundle.py

NEVER "fix" a TLS error with verify=False or pip --trusted-host. That turns a
loud, correct failure into a silent acceptance of any certificate at all.
"""
from __future__ import annotations

import ssl
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "corp-ca-bundle.pem"
STORES = ("ROOT", "CA")


def windows_certs() -> dict[str, str]:
    """PEM text keyed by DER bytes, so a cert in two stores is kept once."""
    if not hasattr(ssl, "enum_certificates"):
        print("ssl.enum_certificates is Windows-only; nothing to collect.")
        return {}
    collected: dict[bytes, str] = {}
    for store in STORES:
        try:
            entries = ssl.enum_certificates(store)
        except Exception as exc:                      # store may not exist
            print(f"  [skip] store {store}: {exc}")
            continue
        kept = 0
        for der, encoding, trust in entries:
            # trust is True for "trusted for all purposes", or a set of OIDs.
            if encoding != "x509_asn" or trust is False:
                continue
            if der not in collected:
                collected[der] = ssl.DER_cert_to_PEM_cert(der)
                kept += 1
        print(f"  [ok]   store {store}: {kept} certificate(s)")
    return {ssl.DER_cert_to_PEM_cert(d): p for d, p in collected.items()}


def certifi_bundle() -> str:
    try:
        import certifi
    except ImportError:
        print("  [warn] certifi not installed -- public roots will be missing")
        return ""
    return Path(certifi.where()).read_text(encoding="utf-8")


def main() -> int:
    print(f"Building {OUT.name}")
    pems = list(windows_certs().values())
    public = certifi_bundle()

    seen = set()
    blocks = []
    for block in (public.split("-----END CERTIFICATE-----")
                  if public else []):
        if "BEGIN CERTIFICATE" in block:
            blocks.append(block + "-----END CERTIFICATE-----\n")
    for pem in pems:
        if pem not in seen:
            seen.add(pem)
            blocks.append(pem)

    text = "".join(blocks)
    OUT.write_text(text, encoding="utf-8")
    print(f"  [ok]   wrote {text.count('BEGIN CERTIFICATE')} certificate(s) "
          f"to {OUT}")
    print("\nPoint Python at it (doctor does this automatically):")
    print(f'  set REQUESTS_CA_BUNDLE={OUT}')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
