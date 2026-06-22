# data-gov-collibra-data-contract

Aplicação Django para conectar ao Collibra, listar UUIDs de Assets (foco em `Table`)
e publicar **Data Contracts** como Assets do tipo **`SLA - Data Contract`**, criando
o relacionamento com a `Table` alvo a partir de um arquivo JSON.

Especificação completa: [`docs/PRD-collibra-data-contract.md`](docs/PRD-collibra-data-contract.md).

## Stack

- **Frontend / Backend**: Python / Django (Django REST Framework)
- **Integração de dados**: Collibra REST API (`/rest/2.0`)
- **Validação**: JSON Schema (`schemas/data_contract.schema.json`)

## Setup

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # preencha COLLIBRA_* e DJANGO_SECRET_KEY
python manage.py migrate
python manage.py runserver
```

## Interfaces

### Web (Django templates)

- `/` — listar Assets / UUIDs (filtros por tipo, nome, domínio, comunidade)
- `/publish/` — upload do JSON do Data Contract e publicação (com dry-run)
- `/executions/` — histórico de execuções
- `/admin/` — Django admin

### API (DRF)

```http
GET  /api/assets?type=Table&limit=100
POST /api/contracts/validate           # body: JSON do contrato
POST /api/contracts/publish?dry_run=true
GET  /api/executions/                  # histórico
```

### Management commands (CI/CD)

```bash
python manage.py list_assets --type "Table" --output json
python manage.py validate_contract --file schemas/examples/contract.example.json
python manage.py publish_contract --file contrato.json --dry-run
```

## Estrutura

```
config/            # projeto Django (settings, urls)
collibra_client/   # cliente da Collibra API (client, mapper, exceptions)
contracts/         # app: models, services (sync engine), views, forms, commands
schemas/           # JSON Schema do Data Contract + exemplo
templates/         # template base
docs/              # PRD
```

## Notas de configuração

Os IDs de **Asset Type**, **Attribute Type** e **Relation Type** são específicos da
instância Collibra. O cliente resolve tipos por nome quando possível; defina
`COLLIBRA_RELATION_TYPE_ID` e demais variáveis em `.env` conforme sua instância.
