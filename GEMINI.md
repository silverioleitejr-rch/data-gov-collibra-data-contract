# GEMINI.md — Source of Truth do Projeto

> Este arquivo é a **fonte da verdade** do projeto `data-gov-collibra-data-contract`.
> Toda solicitação de execução, alteração, geração de código ou revisão **DEVE** seguir
> as definições aqui descritas. Em caso de conflito entre uma instrução pontual e este
> documento, **este documento prevalece** — divergências devem ser explicitadas e
> aprovadas antes de prosseguir.

Documentos relacionados:
- Especificação funcional: [`docs/PRD-collibra-data-contract.md`](docs/PRD-collibra-data-contract.md)
- Guia de uso: [`README.md`](README.md)

---

## 1. Propósito do Projeto

Aplicação para **conectar ao Collibra**, **listar UUIDs de Assets** (foco em `Table`)
e **publicar Data Contracts** como Assets do tipo **`SLA - Data Contract`**, criando o
relacionamento com a `Table` alvo a partir de um arquivo **JSON** validado.

Princípios inegociáveis:
- O **arquivo JSON do Data Contract** é a fonte da verdade do contrato; o Collibra é o destino.
- Toda escrita no Collibra é **idempotente** (reexecutar não duplica Assets nem relações).
- Nenhuma operação de escrita ocorre antes da **validação** do contrato.

---

## 2. Arquitetura Técnica

### 2.1 Camadas

| Camada | Responsabilidade | Local |
|---|---|---|
| **Frontend** | Telas (Django Templates) para listagem, upload e histórico | `contracts/templates/`, `templates/` |
| **Backend / API** | Views web + endpoints REST (DRF) | `contracts/views.py`, `contracts/urls.py` |
| **Service layer (Sync Engine)** | Orquestra o fluxo de publicação idempotente | `contracts/services.py` |
| **Validação** | Valida o JSON contra JSON Schema | `contracts/validators.py`, `schemas/` |
| **Integração de dados** | Cliente da Collibra REST API (`/rest/2.0`) | `collibra_client/` |
| **Persistência** | Histórico de execuções (auditoria) | `contracts/models.py` |
| **Operação / CI-CD** | Management commands equivalentes à API | `contracts/management/commands/` |

### 2.2 Regra de dependência (camadas)

```
views / commands  →  services  →  collibra_client
       │                │
       └──────→ validators ←─── schemas
```

- **Direção única**: camadas externas dependem de internas, **nunca o contrário**.
- `collibra_client/` é **framework-agnóstico**: NÃO importa Django. Recebe config por parâmetros.
- `services.py` é a **única** camada que orquestra `collibra_client` + `validators` + `models`.
- `views.py` e os management commands são **finos**: delegam a `services.py`. Sem regra de negócio.
- Regra de negócio de mapeamento JSON→Collibra vive em `collibra_client/mapper.py`.

### 2.3 Fluxo de publicação (obrigatório)

```
validar JSON → resolver Table (UUID/fullName) → upsert Asset SLA
→ aplicar atributos → garantir relação SLA↔Table → registrar Execution
```

---

## 3. Framework e Stack

| Item | Definição | Restrição |
|---|---|---|
| Linguagem | **Python ≥ 3.12** | Use type hints em todo código novo |
| Web framework | **Django 5.0.x** | Não atualizar major sem aprovação |
| API | **Django REST Framework 3.15.x** | Endpoints REST apenas via DRF |
| HTTP client | **requests** | Toda chamada externa passa pelo `CollibraClient` |
| Validação | **jsonschema** (Draft 2020-12) | Schema único em `schemas/data_contract.schema.json` |
| Config | **python-dotenv** + env vars | Sem segredos no código (ver §6) |
| DB | SQLite (dev) / PostgreSQL (prod via `DATABASE_URL`) | Use o ORM; sem SQL cru |
| Testes | **pytest** + **pytest-django** | Ver §5 |

**Dependências**: declaradas em `requirements.txt`. Não adicionar bibliotecas sem
justificativa e sem fixar versão (`>=x,<y`). Preferir a stdlib quando suficiente.

---

## 4. Padrão de Código (Clean Code)

### 4.1 Estilo

- **PEP 8** + **type hints** obrigatórios em assinaturas de funções/métodos.
- Formatação: **black** (line length 100). Lint: **ruff**. Imports: **isort** (perfil black).
- Strings e aspas: padrão do black (aspas duplas).
- Nomes: `snake_case` (funções/variáveis), `PascalCase` (classes), `UPPER_SNAKE` (constantes).
- Docstrings: módulos e funções públicas explicam o **porquê**, não o **o quê**.

### 4.2 Princípios

- **Funções pequenas e com responsabilidade única**; evite funções > ~40 linhas.
- **Sem números/strings mágicos**: extraia para constantes ou config.
- **Early return** em vez de aninhamento profundo.
- **DRY** com parcimônia — não abstraia cedo demais; duplicação tolerável < acoplamento errado.
- **Comentários** apenas para lógica não óbvia ou trade-offs. Código deve se autoexplicar.
- **Sem código morto**, sem `print` de debug, sem imports não usados.

### 4.3 Tratamento de erros

- Erros de integração Collibra: usar as exceções de `collibra_client/exceptions.py`
  (`CollibraError`, `CollibraAuthError`, `CollibraNotFoundError`, `CollibraRequestError`).
- Erros de validação de contrato: `ContractValidationError` (lista de mensagens claras).
- Nunca silenciar exceções (`except: pass`). Logue com contexto e re-lance ou trate.
- Mensagens de erro **acionáveis** e sem vazar segredos.

### 4.4 Logging

- Use o `logging` padrão (config em `settings.LOGGING`). **Nunca** logar credenciais,
  tokens, headers de auth ou corpo de payload com dados sensíveis.
- Níveis: `INFO` para fluxo, `WARNING` para retries/degradação, `ERROR` para falhas.

---

## 5. Regras de Teste

### 5.1 Obrigatoriedade

- Toda nova função de regra de negócio (`services.py`, `mapper.py`, `validators.py`)
  **deve** vir acompanhada de teste.
- Correção de bug **deve** incluir um teste que falha antes e passa depois.
- PRs não são considerados completos sem testes para o comportamento alterado.

### 5.2 Estrutura e ferramentas

- Framework: **pytest** + **pytest-django**.
- Local: `tests/` na raiz ou `contracts/tests/` (um arquivo por módulo: `test_services.py`, etc.).
- Nomeação: `test_<unidade>__<cenário>__<resultado_esperado>`.
- Padrão **AAA** (Arrange, Act, Assert), um conceito por teste.

### 5.3 Isolamento (crítico)

- **Nenhum teste faz chamada real ao Collibra.** O `CollibraClient` é sempre **mockado/fake**.
- O `SyncEngine` recebe o client por injeção (`SyncEngine(client=fake)`) — use isso nos testes.
- Sem rede, sem dependência de instância externa, sem segredos reais.

### 5.4 Cobertura mínima de cenários

- Validador: contrato válido; cada campo obrigatório ausente; tipo/formate inválidos; UUID inválido.
- Mapper: presença/ausência de SLA, owner, version, target por `assetUuid` vs `fullName`.
- SyncEngine: **create**, **update** (asset já existe), **idempotência da relação**
  (relação existente não é duplicada), **dry-run não escreve**, Table inexistente → erro.

### 5.5 Comandos

```bash
pytest                 # toda a suíte
pytest -k services     # subconjunto
ruff check . && black --check . && pytest   # gate de qualidade local
```

---

## 6. Segurança e Configuração

- Segredos **somente** via variáveis de ambiente / `.env` (não versionado). Ver `.env.example`.
- **Proibido** hardcode de `COLLIBRA_*`, `DJANGO_SECRET_KEY`, senhas ou tokens.
- `DEBUG=False` em produção; `ALLOWED_HOSTS` e `CSRF_TRUSTED_ORIGINS` explícitos.
- TLS obrigatório nas chamadas ao Collibra (`COLLIBRA_VERIFY_SSL=true` por padrão).
- IDs específicos da instância (Asset Type, Attribute Type, Relation Type) são **config**,
  resolvidos por nome quando possível — nunca chumbados no código.

---

## 7. Regras de Execução (toda solicitação DEVE seguir)

Ao implementar qualquer pedido neste projeto:

1. **Respeite as camadas** (§2.2). Não importe Django dentro de `collibra_client/`.
2. **Valide antes de escrever**: nenhuma escrita no Collibra sem `validate_contract`.
3. **Mantenha idempotência**: lookup antes de criar; não duplique Assets/relações.
4. **Sem segredos no código** (§6). Use `settings.COLLIBRA` / env vars.
5. **Adicione testes** para todo comportamento novo/alterado (§5), com client mockado.
6. **Atualize a documentação** afetada (`README.md`, PRD) quando o comportamento mudar.
7. **Passe no gate de qualidade**: `ruff check . && black --check . && pytest`.
8. **Não introduza dependências** novas sem fixar versão e justificar.
9. **Migrations**: toda mudança em `models.py` gera `makemigrations` + migration versionada.
10. **Commits**: mensagem clara (o quê + porquê); incluir `Co-authored-by: Ona <no-reply@ona.com>`.

> Se um pedido exigir violar uma destas regras, **pare e sinalize** antes de codificar.

---

## 8. Estrutura de Diretórios (canônica)

```
.
├── GEMINI.md                 # este arquivo (source of truth)
├── README.md                 # guia de uso
├── requirements.txt          # dependências (versões fixadas)
├── .env.example              # template de configuração (sem segredos)
├── manage.py
├── config/                   # projeto Django (settings, urls, wsgi)
├── collibra_client/          # cliente Collibra API (agnóstico de Django)
│   ├── client.py
│   ├── mapper.py
│   └── exceptions.py
├── contracts/                # app principal
│   ├── models.py             # Execution (auditoria)
│   ├── services.py           # Sync Engine (orquestração idempotente)
│   ├── validators.py         # validação JSON Schema
│   ├── serializers.py        # DRF
│   ├── views.py              # web + API (finas)
│   ├── forms.py
│   ├── urls.py
│   ├── templates/contracts/  # UI
│   └── management/commands/  # list_assets, validate_contract, publish_contract
├── schemas/                  # JSON Schema + exemplos
├── templates/                # template base
└── docs/                     # PRD
```

---

## 9. Definition of Done

Uma entrega só é considerada concluída quando:

- [ ] Segue as camadas e regras de execução (§2, §7).
- [ ] Contrato validado antes de qualquer escrita; idempotência preservada.
- [ ] Testes adicionados/atualizados, com `CollibraClient` mockado, todos passando.
- [ ] `ruff`, `black --check` e `pytest` verdes.
- [ ] Sem segredos no código; config via env.
- [ ] Migrations geradas quando houver mudança de modelo.
- [ ] Documentação relevante atualizada.
