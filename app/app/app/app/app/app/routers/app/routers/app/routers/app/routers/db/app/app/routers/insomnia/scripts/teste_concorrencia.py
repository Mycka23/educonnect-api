"""Teste de concorrência da API (somente biblioteca padrão).

Uso:  python scripts/teste_concorrencia.py [http://localhost:8000]

Cenário 1: evento com 1 vaga, 20 participantes tentam se inscrever ao mesmo tempo
           -> exatamente 1 inscrição confirmada.
Cenário 2: o mesmo participante dispara 10 requisições simultâneas
           -> exatamente 1 inscrição criada (as demais devolvem a mesma).
"""
import json
import sys
import threading
import urllib.error
import urllib.request
import uuid
from collections import Counter

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"


def chamar(metodo, caminho, corpo=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(
        BASE + caminho, data=dados, method=metodo, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read() or "null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or "null")


def novo_evento(capacidade):
    _, ev = chamar("POST", "/eventos", {
        "titulo": f"Teste concorrência {uuid.uuid4().hex[:6]}",
        "data_inicio": "2027-05-01T10:00:00", "data_fim": "2027-05-01T12:00:00",
        "capacidade": capacidade,
    })
    chamar("POST", f"/eventos/{ev['id']}/abrir")
    return ev["id"]


def novo_participante():
    s = uuid.uuid4().hex[:8]
    _, p = chamar("POST", "/participantes", {"nome": f"Teste {s}", "email": f"{s}@teste.com"})
    return p["id"]


def disparar(tarefas):
    barreira = threading.Barrier(len(tarefas))
    resultados = [None] * len(tarefas)

    def worker(i, corpo):
        barreira.wait()
        resultados[i] = chamar("POST", "/inscricoes", corpo)

    threads = [threading.Thread(target=worker, args=(i, c)) for i, c in enumerate(tarefas)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    return resultados


# Cenário 1
evento = novo_evento(1)
participantes = [novo_participante() for _ in range(20)]
res = disparar([{"participante_id": p, "evento_id": evento} for p in participantes])
codigos = Counter(r[0] for r in res)
_, resumo = chamar("GET", f"/eventos/{evento}")
print("Cenário 1 - 20 pessoas disputando 1 vaga:", dict(codigos), "| confirmados:", resumo["confirmados"])
assert codigos[201] == 1 and resumo["confirmados"] == 1, "FALHOU: mais de uma vaga ocupada"

# Cenário 2
evento = novo_evento(5)
participante = novo_participante()
res = disparar([{"participante_id": participante, "evento_id": evento}] * 10)
ids = {r[1]["id"] for r in res if r[0] in (200, 201)}
_, resumo = chamar("GET", f"/eventos/{evento}")
print("Cenário 2 - 10 requisições do mesmo participante:", dict(Counter(r[0] for r in res)),
      "| ids distintos:", len(ids), "| confirmados:", resumo["confirmados"])
assert len(ids) == 1 and resumo["confirmados"] == 1, "FALHOU: inscrição duplicada"

print("OK: capacidade e idempotência preservadas.")
