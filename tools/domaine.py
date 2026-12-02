#!/usr/bin/env python3
"""Bascule le site vers un nom de domaine personnalisé (GitHub Pages).

Usage :
  python3 tools/domaine.py --verifier avote2027.fr   # contrôle les réglages DNS, ne modifie rien
  python3 tools/domaine.py avote2027.fr              # remplace l'adresse partout, écrit docs/CNAME, régénère

À ne lancer qu'une fois le DNS correct : sinon GitHub redirige vers un domaine qui ne répond pas encore.
Ensuite : activer le domaine dans GitHub Pages (gh api, voir la fin du script) puis forcer le HTTPS.
"""
import pathlib
import re
import socket
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OLD = "https://jleforestier1.github.io/boussole-2027/"
SOURCES = [ROOT / "docs" / "index.html", ROOT / "tools" / "pages.py"]
GITHUB_A = {"185.199.108.153", "185.199.109.153", "185.199.110.153", "185.199.111.153"}


def dig(name: str, rtype: str) -> list[str]:
    try:
        out = subprocess.run(["dig", "+short", rtype, name, "@1.1.1.1"], capture_output=True, text=True, timeout=15).stdout
    except Exception:
        return []
    return [l.strip().rstrip(".") for l in out.splitlines() if l.strip()]


def verifier(domain: str) -> bool:
    a = set(dig(domain, "A"))
    www = dig("www." + domain, "CNAME")
    ok_a = bool(a) and a <= GITHUB_A
    ok_www = any(x.endswith("github.io") for x in www)
    print(f"A    {domain:<20} {sorted(a) or 'aucun'}  {'OK' if ok_a else 'À CORRIGER (uniquement les 4 adresses GitHub)'}")
    print(f"CNAME www.{domain:<16} {www or 'aucun'}  {'OK' if ok_www else 'À CORRIGER (jleforestier1.github.io)'}")
    extra = a - GITHUB_A
    if extra:
        print("  Adresses A en trop (souvent la page de parking du registraire) :", ", ".join(sorted(extra)))
    return ok_a and ok_www


def basculer(domain: str) -> None:
    new = f"https://{domain}/"
    for p in SOURCES:
        s = p.read_text(encoding="utf-8")
        n = s.count(OLD)
        p.write_text(s.replace(OLD, new), encoding="utf-8")
        print(f"{p.relative_to(ROOT)} : {n} adresse(s) remplacée(s)")
    (ROOT / "docs" / "CNAME").write_text(domain + "\n", encoding="utf-8")
    print("docs/CNAME écrit")
    subprocess.run([sys.executable, str(ROOT / "build.py")], check=True)
    print(f"\nEnsuite :\n  gh api -X PUT repos/jleforestier1/boussole-2027/pages -f cname={domain}\n"
          f"  (puis, une fois le certificat émis) gh api -X PUT repos/jleforestier1/boussole-2027/pages -F https_enforced=true")


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--verifier":
        sys.exit(0 if verifier(args[1]) else 1)
    if len(args) == 1 and re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", args[0]):
        basculer(args[0])
        sys.exit(0)
    print(__doc__)
    sys.exit(1)
