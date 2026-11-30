"""Local-only domain aliases for the district and company sites."""
import argparse
import os
from pathlib import Path
import re

TOWER_DOMAIN = "www.toweragent.com"
COMPANY_DOMAINS = {
    "biz": "www.bizdistrik.com",
    "cloudsoft": "www.cloudsoft-bizdistrik.com",
    "furniworks": "www.furniworks-bizdistrik.com",
    "quickdeliver": "www.quickdeliver-bizdistrik.com",
    "techmart": "www.techmart-bizdistrik.com",
    "jne": "www.jne-bizdistrik.com",
    "jt-cargo": "www.jtcargo-bizdistrik.com",
    "pos-logistik": "www.poslogistik-bizdistrik.com",
}
SITE_DOMAINS = {TOWER_DOMAIN: None, **{domain: slug for slug, domain in COMPANY_DOMAINS.items()}}
LOCAL_HOSTS = {alias: slug for domain, slug in SITE_DOMAINS.items()
               for alias in (domain, domain.removeprefix("www."))}
BEGIN = "# BEGIN BIZ DISTRICT LOCAL DOMAINS"
END = "# END BIZ DISTRICT LOCAL DOMAINS"


def hostname(host):
    return host.split(":", 1)[0].lower().rstrip(".")


def hosts_path():
    return Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/drivers/etc/hosts"


def hosts_with_domains(text, *, remove=False):
    pattern = re.compile(r"(?m)^" + re.escape(BEGIN) + r"\r?\n.*?^" + re.escape(END) + r"(?:\r?\n|$)", re.S)
    existing = pattern.search(text)
    if (BEGIN in text or END in text) and existing is None:
        raise ValueError("Blok domain lokal tidak lengkap. Periksa file hosts.")
    cleaned = pattern.sub("", text)
    if remove:
        return cleaned
    for line in cleaned.splitlines():
        fields = line.partition("#")[0].split()
        if len(fields) > 1 and any(alias.lower() in LOCAL_HOSTS for alias in fields[1:]):
            raise ValueError("Nama domain sudah diatur di luar blok BIZ District. Periksa file hosts.")
    newline = "\r\n" if "\r\n" in text else "\n"
    block = newline.join([BEGIN, *("127.0.0.1 " + alias for alias in LOCAL_HOSTS), END, ""])
    return cleaned + ("" if not cleaned or cleaned.endswith("\n") else newline) + block


def enabled():
    return os.environ.get('BIZ_LOCAL_DOMAINS','1').strip().lower() not in {'0','false','no'}


def configured():
    if not enabled():
        return False
    try:
        text = hosts_path().read_text(encoding="utf-8-sig")
    except OSError:
        return False
    mappings = {}
    for line in text.splitlines():
        fields = line.partition("#")[0].split()
        if len(fields) > 1:
            mappings.update({alias.lower(): fields[0] for alias in fields[1:]})
    return all(mappings.get(alias) == "127.0.0.1" for alias in LOCAL_HOSTS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--remove", action="store_true", help="Hapus hanya alias domain BIZ District.")
    args = parser.parse_args()
    path = hosts_path()
    original = path.read_bytes()
    bom = b"\xef\xbb\xbf" if original.startswith(b"\xef\xbb\xbf") else b""
    updated = hosts_with_domains(original.decode("utf-8-sig"), remove=args.remove)
    try:
        path.write_bytes(bom + updated.encode("utf-8"))
    except PermissionError:
        raise SystemExit("Buka PowerShell sebagai Administrator lalu jalankan perintah ini kembali.")
    print("Alias domain lokal dihapus." if args.remove else "Domain lokal siap. Jalankan kembali electronics/agent.py.")
    if not args.remove:
        print("http://" + TOWER_DOMAIN)
        for domain in COMPANY_DOMAINS.values():
            print("http://" + domain)


if __name__ == "__main__":
    main()
