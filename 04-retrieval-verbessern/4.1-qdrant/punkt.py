"""Zeigt einen gespeicherten Point: uv run python punkt.py 12"""
import sys

from indexieren import SAMMLUNG, verbinde

client = verbinde()
punkt = client.retrieve(SAMMLUNG, ids=[int(sys.argv[1])], with_vectors=True)[0]

print("id:     ", punkt.id)
for key, value in punkt.payload.items():
    print(f"{key + ':':<8}", value)
print("vector: ", [round(x, 3) for x in punkt.vector[:4]], f"… ({len(punkt.vector)} Zahlen)")

info = client.get_collection(SAMMLUNG)
print(f"\nSammlung „{SAMMLUNG}“: {info.points_count} Points, davon im HNSW-Index: {info.indexed_vectors_count}")
