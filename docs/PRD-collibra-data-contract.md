# PRD — Integração de Data Contract (SLA) no Collibra

| Campo | Valor |
|---|---|
| **Título** | Integração de Data Contracts (Asset SLA) no Collibra |
| **Status** | Draft |
| **Versão** | 0.2 |
| **Autor** | Data Governance |
| **Última atualização** | 2026-06-22 |

---

## 1. Resumo Executivo

Este documento especifica um projeto para **conectar-se ao Collibra** com dois objetivos principais:

1. **Descoberta**: autenticar na API do Collibra e **listar os UUIDs dos Assets** (com foco em Assets do tipo `Table`), permitindo localizar os objetos que serão alvo da integração.
2. **Integração**: a partir de um **arquivo JSON de Data Contract**, criar/atualizar via API um Asset do tipo **`SLA - Data Contract`** e **relacioná-lo** ao Asset de objeto correspondente do tipo **`Table`**.

O resultado é uma ferramenta (CLI/serviço) que automatiza o registro de Data Contracts no catálogo de governança, eliminando o cadastro manual e garantindo consistência entre o contrato definido pela equipe de dados e o que está documentado no Collibra.

---

## 2. Contexto e Problema

Atualmente, o registro de Data Contracts no Collibra (quando existe) é manual:

- Não há rastreabilidade automática entre a definição do contrato (arquivo) e o Asset no catálogo.
- Localizar o UUID correto de uma `Table` no Collibra é trabalhoso e propenso a erro.
- O cadastro manual de Assets do tipo `SLA - Data Contract` e seus relacionamentos é lento e inconsistente.

**Oportunidade**: permitir que a definição do Data Contract (versionada em um arquivo JSON, idealmente no mesmo repositório do dado) seja a fonte da verdade, e sincronizá-la com o Collibra via API.

---

## 3. Objetivos e Não-Objetivos

### 3.1 Objetivos

- **O1**: Autenticar de forma segura na API REST do Collibra.
- **O2**: Listar Assets e seus **UUIDs**, com filtros por tipo de Asset (ex.: `Table`), domínio e comunidade.
- **O3**: Validar um arquivo JSON de Data Contract contra um schema definido.
- **O4**: Criar/atualizar um Asset `SLA - Data Contract` a partir do JSON.
- **O5**: Criar o **relacionamento** entre o `SLA - Data Contract` e a `Table` alvo.
- **O6**: Preencher atributos do Data Contract (SLA, owner, descrição, etc.) no Asset.
- **O7**: Operação **idempotente** (executar duas vezes não duplica Assets).

### 3.2 Não-Objetivos

- Não cria/gerencia o ciclo de vida do Asset `Table` (assume-se que já existe no catálogo).
- Não implementa autenticação SSO/RBAC avançado da própria aplicação Django nesta fase (usa auth padrão do Django).
- Não realiza profiling/qualidade de dados (apenas registra o contrato).
- Não gerencia workflows de aprovação do Collibra nesta fase.

---

## 4. Personas e Casos de Uso

| Persona | Necessidade |
|---|---|
| **Data Engineer / Data Owner** | Registrar e versionar o Data Contract de uma tabela e publicá-lo no Collibra. |
| **Data Steward** | Garantir que os contratos no catálogo reflitam a realidade e tenham os relacionamentos corretos. |
| **Plataforma / CI-CD** | Executar a sincronização automaticamente em pipelines (via management command ou API) quando o JSON muda. |

**Casos de uso principais:**

- **UC1 — Listar UUIDs**: o usuário executa o comando de listagem para descobrir o UUID da `Table` alvo.
- **UC2 — Publicar Data Contract**: o usuário fornece o JSON do contrato; a ferramenta cria o Asset `SLA - Data Contract` e o vincula à `Table`.
- **UC3 — Atualizar Data Contract**: ao reexecutar com um JSON alterado, a ferramenta atualiza atributos e relacionamentos sem duplicar.

---

## 5. Requisitos Funcionais

### 5.1 Conexão e Autenticação

- **RF1**: Conectar à instância Collibra via API REST (`/rest/2.0`).
- **RF2**: Suportar autenticação (Basic Auth e/ou OAuth/token), com credenciais lidas de variáveis de ambiente / secrets (nunca hardcoded).
- **RF3**: Validar conectividade e versão da API antes de operar.

### 5.2 Listagem de Assets (Descoberta)

- **RF4**: Listar Assets via endpoint `GET /rest/2.0/assets`.
- **RF5**: Permitir filtros: por **tipo de Asset** (ex.: `Table`), por nome, por **domínio** e **comunidade**.
- **RF6**: Retornar, para cada Asset: `UUID`, `name`, `type`, `domain`, `status`.
- **RF7**: Suportar **paginação** (limit/offset) e exportar resultado em tabela e/ou JSON/CSV.

### 5.3 Validação do JSON de Data Contract

- **RF8**: Carregar o arquivo JSON do Data Contract de um caminho fornecido.
- **RF9**: Validar o JSON contra um **JSON Schema** (campos obrigatórios, tipos, formatos).
- **RF10**: Falhar com mensagens claras quando o contrato for inválido (validação antes de qualquer escrita no Collibra).

### 5.4 Criação/Atualização do Asset SLA - Data Contract

- **RF11**: Resolver o tipo de Asset `SLA - Data Contract` (Asset Type) no Collibra.
- **RF12**: Resolver o **domínio/comunidade** de destino (por nome ou ID, vindo do JSON ou de configuração).
- **RF13**: Verificar se o Asset já existe (por nome/identificador) — **upsert idempotente**.
- **RF14**: Criar via `POST /rest/2.0/assets` ou atualizar via `PATCH`/`PUT`.
- **RF15**: Preencher os **atributos** do Asset a partir do JSON (ver mapeamento na seção 8).

### 5.5 Relacionamento com a Table

- **RF16**: Resolver o UUID da `Table` alvo (informado no JSON ou descoberto via listagem).
- **RF17**: Criar o **relacionamento** entre `SLA - Data Contract` e `Table` via `POST /rest/2.0/relations`, usando o `relationTypeId` correto.
- **RF18**: Não duplicar relacionamento se já existir.

### 5.6 Saída e Relatório

- **RF19**: Ao final, reportar: Assets criados, atualizados, relacionamentos criados e erros.
- **RF20**: Suportar modo **dry-run** (simula sem escrever no Collibra).

---

## 6. Requisitos Não-Funcionais

- **RNF1 — Segurança**: credenciais via secrets/env; sem segredos em log; TLS obrigatório.
- **RNF2 — Idempotência**: reexecuções não geram duplicidade.
- **RNF3 — Observabilidade**: logs estruturados com nível configurável; código de saída diferente para sucesso/erro.
- **RNF4 — Resiliência**: retry com backoff em erros transitórios (HTTP 429/5xx); timeout configurável.
- **RNF5 — Configurabilidade**: URL do Collibra, IDs de tipos/domínios e mapeamentos via arquivo de config/env.
- **RNF6 — Portabilidade**: aplicação Django executável via container (dev container/produção), em CI/CD e localmente (`manage.py`).
- **RNF7 — Performance**: paginação eficiente na listagem; operações em lote quando aplicável.

---

## 7. Stack Técnico (Framework de Desenvolvimento)

| Camada | Tecnologia | Responsabilidade |
|---|---|---|
| **Frontend** | Python / **Django** (Templates + Django Forms; opcional Bootstrap/HTMX) | Telas para upload do JSON, listagem de Assets/UUIDs, visualização do resultado da publicação. |
| **Backend** | Python / **Django** (Django REST Framework para endpoints internos) | Regras de negócio, validação do contrato, orquestração da sincronização, persistência de execuções. |
| **Integração de Dados** | **Collibra API** (REST `/rest/2.0`) via cliente Python (`requests`/`httpx`) | Autenticação, listagem de Assets, criação/atualização de Assets e relacionamentos. |
| **Banco de dados** | PostgreSQL (ou SQLite em dev) | Histórico de execuções, logs de sincronização, cache de IDs de tipos. |
| **Tarefas assíncronas** | Celery + Redis (opcional, para publicações em lote) | Execução assíncrona de publicações e listagens longas. |
| **Qualidade/Validação** | `jsonschema` (validação do Data Contract), `pytest` (testes) | Validação do JSON e testes automatizados. |

### 7.1 Componentes (mapeados no Django)

- **`collibra_client` (app/módulo)**: encapsula chamadas REST ao Collibra (auth, assets, relations, types). Cliente Python reutilizável.
- **`contracts` (Django app)**: models, views, forms e serializers para upload e gestão dos Data Contracts.
- **Contract Loader/Validator**: lê e valida o JSON contra o JSON Schema (`jsonschema`).
- **Mapper**: traduz o JSON para o payload de Asset/atributos/relacionamentos do Collibra.
- **Sync Engine (service layer)**: orquestra upsert idempotente (lookup → create/update → relate).
- **Frontend (Django Templates/Views)**: telas de upload, listagem de UUIDs e relatório de execução.
- **API interna (Django REST Framework)**: endpoints para acionar listagem e publicação programaticamente (CI/CD).
- **Management Commands**: comandos `manage.py` equivalentes ao CLI (`list_assets`, `publish_contract`, `validate_contract`).

### 7.2 Fluxo da Publicação (UC2)

```
[JSON Data Contract]
        |
        v
[Validar contra schema] --inválido--> erro
        |
        v
[Resolver Table UUID] --(JSON ou list-assets)
        |
        v
[Upsert Asset "SLA - Data Contract"]
        |
        v
[Preencher atributos]
        |
        v
[Criar relação SLA <-> Table]
        |
        v
[Relatório de execução]
```

### 7.3 Estrutura de Projeto Django (proposta)

```
data-gov-collibra-data-contract/
├── manage.py
├── requirements.txt              # django, djangorestframework, requests/httpx, jsonschema, psycopg2
├── config/                       # projeto Django
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── collibra_client/              # cliente da Collibra API (integração de dados)
│   ├── client.py                 # auth, GET/POST assets, relations, types
│   ├── mapper.py                 # JSON do contrato -> payload Collibra
│   └── exceptions.py
├── contracts/                    # Django app principal
│   ├── models.py                 # Execution, DataContractRecord
│   ├── services.py               # Sync Engine (upsert idempotente)
│   ├── validators.py             # validação via jsonschema
│   ├── serializers.py            # DRF
│   ├── views.py                  # views web + viewsets DRF
│   ├── forms.py                  # upload e filtros
│   ├── urls.py
│   ├── templates/contracts/      # frontend (listagem, upload, relatório)
│   └── management/commands/      # list_assets, validate_contract, publish_contract
└── schemas/
    └── data_contract.schema.json # JSON Schema do Data Contract
```

---

## 8. Modelo de Dados — JSON do Data Contract

### 8.1 Exemplo de arquivo JSON

```json
{
  "dataContract": {
    "name": "Contrato - vendas.fato_pedidos",
    "version": "1.0.0",
    "description": "Data Contract da tabela de pedidos de vendas.",
    "owner": "data-team-vendas@empresa.com",
    "status": "Active",
    "target": {
      "objectType": "Table",
      "assetUuid": "00000000-0000-0000-0000-000000000000",
      "fullName": "DW.VENDAS.FATO_PEDIDOS"
    },
    "domain": {
      "name": "Vendas",
      "community": "Data Governance"
    },
    "sla": {
      "availability": "99.9%",
      "freshness": "Atualização diária até 06:00 UTC",
      "retention": "365 dias",
      "supportContact": "suporte-dados@empresa.com"
    },
    "schema": [
      { "column": "id_pedido", "type": "BIGINT", "nullable": false, "pii": false },
      { "column": "valor_total", "type": "DECIMAL(18,2)", "nullable": false, "pii": false }
    ],
    "quality": [
      { "rule": "id_pedido único", "dimension": "Uniqueness" },
      { "rule": "valor_total >= 0", "dimension": "Validity" }
    ]
  }
}
```

### 8.2 Mapeamento JSON → Collibra

| Campo JSON | Destino no Collibra |
|---|---|
| `dataContract.name` | `name` do Asset `SLA - Data Contract` |
| `dataContract.description` | Atributo `Description` |
| `dataContract.owner` | Atributo/responsável (Owner) |
| `dataContract.status` | `statusId` do Asset |
| `dataContract.domain` | Domínio/Comunidade de destino |
| `dataContract.sla.*` | Atributos do Asset (SLA, freshness, retention, etc.) |
| `dataContract.target.assetUuid` | UUID da `Table` para o relacionamento |
| `dataContract.target.fullName` | Fallback para resolver a `Table` por nome |

> Observação: os IDs de Asset Type, Attribute Types e Relation Type são específicos da instância Collibra e devem ser parametrizados em configuração.

---

## 9. APIs do Collibra (Referência)

| Operação | Método/Endpoint |
|---|---|
| Autenticar (sessão) | `POST /rest/2.0/auth/sessions` (ou Basic/Token por request) |
| Listar Assets | `GET /rest/2.0/assets` |
| Obter Asset | `GET /rest/2.0/assets/{assetId}` |
| Criar Asset | `POST /rest/2.0/assets` |
| Atualizar Asset | `PATCH /rest/2.0/assets/{assetId}` |
| Atributos | `POST /rest/2.0/attributes` |
| Criar relação | `POST /rest/2.0/relations` |
| Tipos de Asset | `GET /rest/2.0/assetTypes` |
| Tipos de relação | `GET /rest/2.0/relationTypes` |

---

## 10. Interfaces (Django)

A aplicação expõe três formas de uso sobre a mesma camada de serviço: **UI web**, **API REST interna** e **management commands**.

### 10.1 Frontend (Django Templates/Views)

| Tela | Descrição |
|---|---|
| **Listagem de Assets** | Formulário de filtros (tipo `Table`, domínio, comunidade) que consulta o Collibra e exibe UUIDs em tabela paginada, com export JSON/CSV. |
| **Upload de Data Contract** | Upload do arquivo JSON, validação imediata contra o schema e pré-visualização do mapeamento. |
| **Publicação** | Botão para publicar (com opção `dry-run`); exibe relatório (criado/atualizado/relacionado/erros). |
| **Histórico de Execuções** | Lista execuções anteriores, status e detalhes/log de cada sincronização. |

### 10.2 API interna (Django REST Framework)

```http
GET  /api/assets?type=Table&domain=Vendas        # lista UUIDs de Assets
POST /api/contracts/validate                      # valida JSON do contrato
POST /api/contracts/publish?dry_run=true          # publica (simulação)
POST /api/contracts/publish                        # publica no Collibra
GET  /api/executions/{id}                          # status de uma execução
```

### 10.3 Management Commands (CI/CD e operação)

```bash
# Listar UUIDs de Assets do tipo Table
python manage.py list_assets --type "Table" --domain "Vendas" --output json

# Validar o JSON do contrato (sem escrever)
python manage.py validate_contract --file contrato.json

# Publicar o Data Contract (dry-run)
python manage.py publish_contract --file contrato.json --dry-run

# Publicar de verdade
python manage.py publish_contract --file contrato.json
```

### 10.4 Configuração (settings / variáveis de ambiente)

```bash
# Collibra
COLLIBRA_BASE_URL=https://<org>.collibra.com
COLLIBRA_USERNAME=...
COLLIBRA_PASSWORD=...          # ou COLLIBRA_TOKEN

# Django
DJANGO_SECRET_KEY=...
DJANGO_DEBUG=false
DATABASE_URL=postgres://user:pass@host:5432/datacontract

# Opcional (tarefas assíncronas)
CELERY_BROKER_URL=redis://localhost:6379/0
```

---

## 11. Critérios de Aceite

- **CA1**: `list-assets --type "Table"` retorna lista com UUIDs corretos e paginação funcional.
- **CA2**: JSON inválido é rejeitado com mensagem clara, sem escrever no Collibra.
- **CA3**: `publish-contract` cria o Asset `SLA - Data Contract` com os atributos mapeados.
- **CA4**: O relacionamento `SLA - Data Contract` ↔ `Table` é criado corretamente.
- **CA5**: Reexecutar `publish-contract` com o mesmo JSON **não duplica** Asset nem relação.
- **CA6**: `--dry-run` não realiza nenhuma escrita.
- **CA7**: Credenciais nunca aparecem em logs.

---

## 12. Métricas de Sucesso

- Tempo médio de publicação de um Data Contract < 30s.
- Redução do cadastro manual de Data Contracts em > 90%.
- 0 duplicidades de Assets/relacionamentos em reexecuções.
- 100% dos contratos publicados com relacionamento à `Table`.

---

## 13. Riscos e Mitigações

| Risco | Impacto | Mitigação |
|---|---|---|
| IDs de tipos/atributos variam por instância | Falha de mapeamento | Resolver IDs por nome em runtime + cache em config |
| Rate limiting da API (429) | Falhas intermitentes | Retry com backoff exponencial |
| `Table` alvo inexistente | Relacionamento falha | Validar existência antes; erro claro |
| Mudança de schema da API Collibra | Quebra de integração | Fixar versão `/rest/2.0`; testes de contrato |
| Vazamento de credenciais | Segurança | Secrets/env; mascaramento em logs |

---

## 14. Fora de Escopo / Fases Futuras

- Interface web para edição de Data Contracts.
- Sincronização bidirecional (Collibra → arquivo).
- Workflows de aprovação no Collibra.
- Validação automática de qualidade de dados contra o contrato.

---

## 15. Glossário

| Termo | Definição |
|---|---|
| **Asset** | Objeto no catálogo Collibra (ex.: Table, Column, SLA). |
| **UUID** | Identificador único do Asset no Collibra. |
| **Data Contract** | Acordo formal sobre estrutura, qualidade e SLA de um dado. |
| **SLA - Data Contract** | Tipo de Asset no Collibra que representa o contrato/SLA. |
| **Relation** | Relacionamento tipado entre dois Assets. |
| **Domain/Community** | Estrutura organizacional do catálogo Collibra. |
| **Django** | Framework web Python usado no frontend e backend da aplicação. |
| **DRF** | Django REST Framework — usado para os endpoints REST internos. |
| **Management Command** | Comando `manage.py` do Django, usado para operação e CI/CD. |
