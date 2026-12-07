# Lösung 6.4

Gemessen mit qwen3:8b lokal, Qdrant lokal, Langfuse 4.88.0 und dem Paket langfuse 5.3.0.

## 1. Der Endpoint `/feedback`

In `api.py` kommt der Client von Langfuse zu den Importen:

```python
from langfuse import Langfuse
```

Vor `stream` das Modell für den Body und der Endpoint:

```python
class Feedback(BaseModel):
    trace_id: str
    gut: bool


@app.post("/feedback")
def feedback(urteil: Feedback, rolle: str = Depends(rolle_aus)):
    """Daumen hoch oder runter: das Urteil als Score am Trace in Langfuse."""
    client = LangfuseSpur.client or Langfuse(base_url=os.environ["LANGFUSE_BASE_URL"])
    client.create_score(trace_id=urteil.trace_id, name="feedback",
                        value=1 if urteil.gut else 0, data_type="BOOLEAN")
    return {"trace_id": urteil.trace_id, "gut": urteil.gut}
```

`rolle` benutzen wir nicht weiter. Über `Depends(rolle_aus)` darf aber nur ein Feedback schicken, wer einen gültigen
Schlüssel hat; ein falscher bekommt 401 wie bei `/antwort`.

## 2. Ausprobieren

```bash
curl -i localhost:8080/antwort -H "X-API-Key: $API_KEY_ALLE" --json '{"frage": "Darf ich WhatsApp auf den Firmenlaptop packen?"}'; echo
```

Im Header steht zum Beispiel `x-trace-id: 685a136349c24a4886280a6a0f5b4c12`. Dann:

```bash
curl localhost:8080/feedback -H "X-API-Key: $API_KEY_ALLE" --json '{"trace_id": "685a136349c24a4886280a6a0f5b4c12", "gut": false}'; echo
```

Antwort: `{"trace_id":"685a136349c24a4886280a6a0f5b4c12","gut":false}`. In Langfuse steht beim Trace oben, gleich
neben der Dauer, `feedback: False`.

## 3. Feedback direkt nach dem Neustart

`LangfuseSpur.client` legt erst der erste Trace an. Kommt nach einem Neustart zuerst ein Feedback, ist es noch
`None`. Darum steht in der Lösung `LangfuseSpur.client or Langfuse(…)`: Fehlt der Client, legen wir einen an, mit
derselben ausdrücklichen Adresse. Ausprobiert: Nach dem Neustart kam das Feedback zu einem älteren Trace als
Erstes, und der Score `feedback: True` stand danach in Langfuse. Mit nur `LangfuseSpur.client.create_score(…)`
gäbe es an dieser Stelle einen `AttributeError` und die Antwort 500.

## 4. Warum reicht die Trace-ID?

Die ID ist überall dieselbe: im Header der Antwort, in `spuren.jsonl` und in Langfuse. Der Server muss sich also
nichts über die Anfrage merken, um das Urteil später zuzuordnen. Das ist der Gewinn aus 6.3: Eine ID pro Anfrage
verbindet alles, was später zu dieser Anfrage kommt, ob Meldung, Feedback oder Bewertung.

Eine Grenze gibt es: Der Server prüft nicht, ob die ID zu einer echten Anfrage gehört oder ob der Aufrufer sie
gestellt hat. In einer echten App würdest du das Feedback darum nur für eigene Anfragen annehmen.
