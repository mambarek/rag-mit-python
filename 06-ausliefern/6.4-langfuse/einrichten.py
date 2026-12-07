"""Neu in 6.4: Richtet Langfuse einmal ein. Schreibt langfuse.env mit Zufallswerten für
alle Passwörter und Schlüssel und trägt drei Werte für unseren Code in die .env ein.

  uv run python einrichten.py
"""
import secrets
from pathlib import Path

HIER = Path(__file__).parent
LANGFUSE_ENV = HIER / "langfuse.env"  # für die Container, nicht im Repository
KURS_ENV = HIER.parents[1] / ".env"  # für unseren Code


def zufall():
    return secrets.token_urlsafe(24)


def main():
    if LANGFUSE_ENV.exists():
        # SALT und ENCRYPTION_KEY schützen die Schlüssel in der Datenbank; neue Werte passen
        # nicht mehr zu den Volumes. Neu anfangen: docker compose down -v, Datei löschen.
        raise SystemExit("langfuse.env gibt es schon, nichts geändert.")
    pg, minio, redis = zufall(), zufall(), zufall()
    oeffentlich, geheim = f"pk-lf-{secrets.token_hex(16)}", f"sk-lf-{secrets.token_hex(16)}"
    werte = {
        # Langfuse selbst
        "SALT": zufall(),
        "ENCRYPTION_KEY": secrets.token_hex(32),  # genau 64 Hex-Zeichen
        "NEXTAUTH_SECRET": zufall(),
        # die Datenbanken und Speicher dahinter
        "POSTGRES_USER": "postgres",
        "POSTGRES_PASSWORD": pg,
        "POSTGRES_DB": "postgres",
        "DATABASE_URL": f"postgresql://postgres:{pg}@postgres:5432/postgres",
        "CLICKHOUSE_USER": "clickhouse",
        "CLICKHOUSE_PASSWORD": zufall(),
        "MINIO_ROOT_USER": "minio",
        "MINIO_ROOT_PASSWORD": minio,
        "REDIS_AUTH": redis,
        "LANGFUSE_AI_GATEWAY_REDIS_AUTH": redis,
        # beim ersten Start angelegt: Organisation, Projekt mit Schlüsseln, ein Benutzer
        "LANGFUSE_INIT_ORG_ID": "kurs",
        "LANGFUSE_INIT_ORG_NAME": "Kurs",
        "LANGFUSE_INIT_PROJECT_ID": "rag-mit-python",
        "LANGFUSE_INIT_PROJECT_NAME": "RAG mit Python",
        "LANGFUSE_INIT_PROJECT_PUBLIC_KEY": oeffentlich,
        "LANGFUSE_INIT_PROJECT_SECRET_KEY": geheim,
        "LANGFUSE_INIT_USER_EMAIL": "kurs@example.com",
        "LANGFUSE_INIT_USER_NAME": "Kurs",
        "LANGFUSE_INIT_USER_PASSWORD": zufall(),
    }
    for art in ("EVENT_UPLOAD", "MEDIA_UPLOAD", "BATCH_EXPORT"):  # Zugang zu MinIO
        werte[f"LANGFUSE_S3_{art}_ACCESS_KEY_ID"] = "minio"
        werte[f"LANGFUSE_S3_{art}_SECRET_ACCESS_KEY"] = minio
    text = "".join(f"{name}={wert}\n" for name, wert in werte.items())
    LANGFUSE_ENV.write_text(text, encoding="utf-8")
    print(f"Geschrieben: {LANGFUSE_ENV.name}")

    bisher = KURS_ENV.read_text(encoding="utf-8") if KURS_ENV.exists() else ""
    zeilen = [z for z in bisher.splitlines() if not z.startswith("LANGFUSE_")]
    zeilen += [f"LANGFUSE_PUBLIC_KEY={oeffentlich}", f"LANGFUSE_SECRET_KEY={geheim}",
               "LANGFUSE_BASE_URL=http://localhost:3000"]
    KURS_ENV.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    print("In .env: LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_BASE_URL")
    print("Anmelden: http://localhost:3000 mit kurs@example.com,")
    print(f"das Passwort steht in {LANGFUSE_ENV.name} unter LANGFUSE_INIT_USER_PASSWORD")


if __name__ == "__main__":
    main()
