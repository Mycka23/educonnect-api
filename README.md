# EduConnect – API de Inscrições em Eventos

API em **FastAPI + MySQL 8** para gerenciar participantes, eventos e inscrições, garantindo que a
**capacidade nunca seja ultrapassada**, mesmo com inscrições simultâneas.

## Como executar

Requisitos: apenas **Docker** e **Docker Compose**.

```bash
docker compose up --build
```

Isso sobe o MySQL (criando as tabelas via `db/init.sql`) e a API, que só inicia depois que o banco estiver saudável.

| Recurso | URL |
|---|---|
| API | http://localhost:8000 |
| Swagger (docs interativa) | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |

Para recriar o banco do zero (o `init.sql` só roda na primeira criação do volume):

```bash
docker compose down -v && docker compose up --build
```

## Testando

- **Insomnia:** importe `insomnia/EduConnect_Insomnia_Collection.json` (*Application → Import*).
  As rotas estão organizadas em pastas e usam variáveis do ambiente (`base_url`, `participante_id`, `evento_id` ...)
  já configuradas para um banco recém-criado.
  Ordem sugerida: cadastrar participantes → cadastrar eventos → abrir eventos → inscrições → relatórios → cancelar/encerrar/excluir.
- **Concorrência:** com a API no ar, rode `python scripts/teste_concorrencia.py` (só biblioteca padrão).
  Ele dispara 20 inscrições simultâneas em um evento de 1 vaga e 10 requisições simultâneas do mesmo participante.

## Rotas

| Método | Rota | Descrição |
|---|---|---|
| POST | `/participantes` | Cadastrar participante |
| GET | `/participantes` | Listar participantes |
| GET | `/participantes/{id}` | Consultar participante |
| PUT | `/participantes/{id}` | Atualizar participante |
| DELETE | `/participantes/{id}` | Excluir (somente sem inscrições) |
| GET | `/participantes/{id}/inscricoes` | **Inscrições de um participante** (`?situacao=`) |
| POST | `/eventos` | Cadastrar evento (nasce `PLANEJADO`) |
| GET | `/eventos` | Listar eventos (`?situacao=`) com confirmados e vagas restantes |
| GET | `/eventos/disponiveis` | **Eventos disponíveis** (ABERTOS com vagas) |
| GET | `/eventos/{id}` | Consultar evento |
| PUT | `/eventos/{id}` | Atualizar evento (capacidade não pode ficar abaixo dos confirmados) |
| DELETE | `/eventos/{id}` | Excluir (somente sem inscrições) |
| POST | `/eventos/{id}/abrir` | **Abrir para inscrições** (PLANEJADO → ABERTO) |
| POST | `/eventos/{id}/encerrar` | ABERTO → ENCERRADO |
| POST | `/eventos/{id}/cancelar` | PLANEJADO/ABERTO → CANCELADO |
| GET | `/eventos/{id}/participantes` | **Participantes inscritos no evento** |
| POST | `/inscricoes` | **Realizar inscrição** |
| GET | `/inscricoes/{id}` | Consultar inscrição |
| POST | `/inscricoes/{id}/cancelar` | **Cancelar inscrição** (libera a vaga) |
| GET | `/relatorios/confirmados-por-evento` | Confirmados por evento |
| GET | `/relatorios/vagas-restantes` | Vagas restantes por evento |
| GET | `/relatorios/eventos-sem-inscricoes` | Eventos sem nenhuma inscrição confirmada |
| GET | `/relatorios/participantes-multiplos-eventos` | Participantes em mais de um evento |
| GET | `/relatorios/eventos-lotados` | Eventos que atingiram a capacidade |

### Exemplo

```bash
curl -X POST localhost:8000/participantes -H 'Content-Type: application/json' \
     -d '{"nome":"Ana Souza","email":"ana@exemplo.com"}'
curl -X POST localhost:8000/eventos -H 'Content-Type: application/json' \
     -d '{"titulo":"Workshop","data_inicio":"2027-01-20T19:00:00","data_fim":"2027-01-20T22:00:00","capacidade":1}'
curl -X POST localhost:8000/eventos/1/abrir
curl -X POST localhost:8000/inscricoes -H 'Content-Type: application/json' \
     -d '{"participante_id":1,"evento_id":1}'
```

## Como a consistência é garantida

1. **Lock pessimista por evento.** Toda inscrição/cancelamento começa com `SELECT ... FOR UPDATE` na linha
   do evento. Operações concorrentes sobre o mesmo evento são serializadas pelo MySQL; só depois de obter
   o lock a API conta as inscrições `CONFIRMADA` e compara com a capacidade. Com 1 vaga e N requisições
   simultâneas, só uma é confirmada; as demais recebem `409 Evento lotado`.
2. **`READ COMMITTED`** na conexão, para que a contagem feita após o lock enxergue as inscrições já
   commitadas por outras transações.
3. **Idempotência / sem duplicidade.** Existe `UNIQUE (participante_id, evento_id)` no banco. Repetir a
   inscrição de quem já está `CONFIRMADA` devolve `200` com a mesma inscrição (a primeira vez retorna `201`).
   A restrição única também funciona como rede de segurança.
4. **Cancelamento libera a vaga.** A inscrição vira `CANCELADA` (mantendo histórico) e deixa de ser contada.
   Se a pessoa se inscrever de novo, a mesma linha é reativada (por isso a unicidade por participante/evento).
5. **Somente eventos `ABERTO`** recebem novas inscrições (`409` nos demais casos).

### Decisões de domínio

- "Eventos sem nenhuma inscrição" considera inscrições **confirmadas** (um evento só com inscrições
  canceladas também aparece).
- "Participantes em mais de um evento" considera inscrições **confirmadas**.
- Eventos `ENCERRADO`/`CANCELADO` não podem ser editados; cancelar o evento não cancela automaticamente suas inscrições.
- Participantes e eventos com inscrições não podem ser excluídos (`409`).

## Estrutura

```
.
├── app/
│   ├── main.py            # aplicação FastAPI
│   ├── database.py        # engine/sessão (READ COMMITTED)
│   ├── models.py          # modelos SQLAlchemy
│   ├── schemas.py         # schemas Pydantic
│   ├── services.py        # lock, contagem e consultas de resumo
│   └── routers/           # participantes, eventos, inscrições, relatórios
├── db/init.sql            # criação das tabelas MySQL
├── insomnia/              # collection do Insomnia
├── scripts/teste_concorrencia.py
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```
