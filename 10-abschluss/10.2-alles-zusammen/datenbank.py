"""Neu in 8.2: die Tabellen der Nordwind GmbH in SQLite, und SQL vom Modell sicher lesen.

uv run python datenbank.py     baut nordwind.db aus tabellen.sql
"""
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

HIER = Path(__file__).parent
QUELLE = HIER / "tabellen.sql"  # als Text im Repository, lesbar auf GitHub
DATEI = HIER / "nordwind.db"  # wird gebaut, nicht eingecheckt

# Rolle -> Tabellen, die sie lesen darf
TABELLEN = {"alle": ["kurse"], "personal": ["kurse", "urlaub"]}
# Funktionen ohne Nebenwirkung; alles andere lehnt der Wächter ab
FUNKTIONEN = frozenset({
    "count", "sum", "total", "avg", "min", "max", "round", "abs",
    "lower", "upper", "length", "substr", "instr", "replace", "trim", "like", "glob",
    "coalesce", "ifnull", "nullif", "iif", "date", "strftime", "julianday"})
ZEILEN = 50  # höchstens so viele Zeilen kommen zurück
FRIST = 1.0  # Sekunden, dann bricht SQLite ab


def baue(datei=None, quelle=QUELLE):
    """Baut die Datei jedes Mal neu aus tabellen.sql."""
    datei = datei or DATEI
    datei.unlink(missing_ok=True)
    con = sqlite3.connect(datei)
    try:
        con.executescript(quelle.read_text(encoding="utf-8"))
    finally:
        con.close()


def verbinde(datei=None):
    """Nur lesend: mode=ro in der URI. as_uri() schreibt Sonderzeichen wie # richtig."""
    datei = datei or DATEI  # erst hier nachsehen: Tests setzen DATEI auf eine eigene Datei
    if not datei.exists():
        raise SystemExit("nordwind.db fehlt. Erst: uv run python datenbank.py")
    return sqlite3.connect(datei.resolve().as_uri() + "?mode=ro", uri=True)


def beispiele(con, tabelle, n=3):
    # der Name kommt aus TABELLEN, nie vom Modell
    cur = con.execute(f"SELECT * FROM {tabelle} LIMIT {n}")
    kopf = [d[0] for d in cur.description]
    return f"Beispielzeilen aus {tabelle}:\n" + "\n".join(
        " | ".join(f"{k}={v}" for k, v in zip(kopf, zeile)) for zeile in cur.fetchall())


def beschreibung(tabellen, datei=None):
    """Was das Modell über die Tabellen erfährt: CREATE TABLE und drei Beispielzeilen."""
    con = verbinde(datei)
    try:
        frage = "SELECT sql FROM sqlite_master WHERE name = ?"
        schema = [con.execute(frage, (t,)).fetchone()[0] for t in tabellen]
        return "\n\n".join([*schema, *(beispiele(con, t) for t in tabellen)])
    finally:
        con.close()


@dataclass
class Auszug:
    spalten: list[str]
    zeilen: list[tuple]
    gekuerzt: bool  # es gab mehr als ZEILEN
    gelesen: list[str]  # Tabellen, die der Wächter zum Lesen freigegeben hat
    fehler: str | None  # nur für die Spur, nie für den Nutzer


def waechter(tabellen):
    """Der Authorizer: SQLite fragt ihn vor jedem Schritt der Abfrage um Erlaubnis."""
    gelesen = []

    def pruefe(aktion, arg1, arg2, datenbank, ausloeser):
        if aktion == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        # bei SQLITE_READ ist arg1 die Tabelle, arg2 die Spalte
        if aktion == sqlite3.SQLITE_READ and arg1 in tabellen:
            if arg1 not in gelesen:
                gelesen.append(arg1)
                gelesen.sort()
            return sqlite3.SQLITE_OK
        if aktion == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in FUNKTIONEN:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY  # schreiben, ATTACH, PRAGMA, fremde Tabellen, ...

    return pruefe, gelesen


def lies(sql, tabellen, datei=None, frist=FRIST):
    """Führt SQL vom Modell aus, fünffach gesichert. Wirft nie: Fehler stehen im Auszug."""
    if not sql.strip().lower().startswith(("select", "with")):
        return Auszug([], [], False, [], "nur SELECT")
    pruefe, gelesen = waechter(tabellen)
    con = None
    try:
        con = verbinde(datei)  # 1. nur lesend
        con.setconfig(sqlite3.SQLITE_DBCONFIG_DEFENSIVE, True)
        con.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
        con.set_authorizer(pruefe)  # 2. Freigabeliste
        ende = time.monotonic() + frist
        con.set_progress_handler(lambda: time.monotonic() > ende, 10_000)  # 3. Zeitgrenze
        cur = con.execute(sql)  # 4. execute nimmt genau eine Anweisung
        zeilen = cur.fetchmany(ZEILEN + 1)  # 5. höchstens ZEILEN, eine mehr zum Erkennen
        spalten = [d[0] for d in cur.description or []]
        return Auszug(spalten, zeilen[:ZEILEN], len(zeilen) > ZEILEN, gelesen, None)
    except (sqlite3.Error, ValueError, SystemExit) as e:  # ValueError: ungültiger Text
        return Auszug([], [], False, gelesen, f"{type(e).__name__}: {e}")
    finally:
        if con is not None:
            con.close()


def leer(auszug):
    """Keine Zeilen, oder nur NULL (etwa AVG über nichts)."""
    return all(w is None for zeile in auszug.zeilen for w in zeile)


def main():
    baue()
    con = verbinde()
    for tabelle in ("kurse", "urlaub"):
        n = con.execute(f"SELECT COUNT(*) FROM {tabelle}").fetchone()[0]
        print(f"{tabelle}: {n} Zeilen")
    con.close()


if __name__ == "__main__":
    main()
