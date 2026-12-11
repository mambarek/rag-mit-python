"""Neu in 9.2: Die Netzwache zeigt, wohin ein Programm Verbindungen aufbauen will.

Ein Proxy ist ein Vermittler: Programme, die die Variablen HTTPS_PROXY und HTTP_PROXY
beachten, bauen ihre Verbindungen nach außen über ihn auf. Die Netzwache schreibt jeden
Wunsch ins Protokoll und lehnt ihn mit 403 („verboten“) ab. Was die Variablen nicht
beachtet, sieht sie nicht.

Starten:  python netzwache.py --protokoll messung/netz.log [--verdeckt]
Dann im anderen Terminal: HTTPS_PROXY=http://127.0.0.1:8899 HTTP_PROXY=http://127.0.0.1:8899
NO_PROXY=localhost,127.0.0.1 python <skript>
"""
import argparse
import json
import socketserver
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

PORT = 8899  # nicht 8000, den nutzt oft ein anderer Dienst


def ziel(zeile):
    """Wohin will die Anfrage? HTTPS: „CONNECT host:443 …“, HTTP: „GET http://host/…“."""
    teile = zeile.split()
    if len(teile) < 2:
        return "?"
    if teile[0].upper() == "CONNECT":
        return teile[1]
    try:
        url = urlsplit(teile[1])
        port = url.port or (443 if url.scheme == "https" else 80)
    except ValueError:  # etwa „http://[x/“ oder ein Port, den es nicht gibt
        return "?"
    return f"{url.hostname}:{port}" if url.hostname else "?"


def verdecke(adresse):
    """Den Namen weglassen, den Port behalten: für Aufnahmen ohne Firmennamen."""
    _, _, port = adresse.rpartition(":")
    return f"verdeckt:{port}"


class Halter(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            zeile = self.rfile.readline(65536).decode("latin-1").strip()
            adresse = ziel(zeile)
            eintrag = {"zeit": time.strftime("%H:%M:%S"),
                       "methode": zeile.split()[0] if zeile else "",
                       "ziel": verdecke(adresse) if self.server.verdeckt else adresse}
            protokoll = self.server.protokoll
            with self.server.sperre, protokoll.open("a", encoding="utf-8") as datei:
                datei.write(json.dumps(eintrag, ensure_ascii=False) + "\n")
            print(f"{eintrag['zeit']}  {eintrag['methode']:8} {eintrag['ziel']}  abgelehnt",
                  flush=True)
        finally:  # abgelehnt wird immer, auch wenn oben etwas schiefgeht
            self.wfile.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n"
                             b"Connection: close\r\n\r\n")


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def starte(port, protokoll, verdeckt=False):
    """Bindet an 127.0.0.1 und gibt den Server zurück; serve_forever startet ihn."""
    server = Server(("127.0.0.1", port), Halter)
    server.protokoll = Path(protokoll)
    server.protokoll.parent.mkdir(parents=True, exist_ok=True)
    server.protokoll.touch()  # leer heißt „keine Verbindung“, fehlt heißt „falscher Pfad“
    server.verdeckt = verdeckt
    server.sperre = threading.Lock()  # mehrere Anfragen gleichzeitig, eine Datei
    return server


def main():
    teil = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    teil.add_argument("--port", type=int, default=PORT)
    teil.add_argument("--protokoll", default="messung/netz.log")
    teil.add_argument("--verdeckt", action="store_true", help="Namen der Ziele weglassen")
    args = teil.parse_args()
    server = starte(args.port, args.protokoll, args.verdeckt)
    print(f"Netzwache auf 127.0.0.1:{args.port}, Protokoll {args.protokoll}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
