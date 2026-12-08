# Agente de entrada de pedidos para ERP

Lê pedidos de compra em PDF com IA, encontra os produtos no cadastro e prepara tudo para uma pessoa aprovar antes de entrar no ERP.

**Em desenvolvimento.** Hoje a API recebe o PDF, extrai os dados com IA, encontra os produtos no cadastro, aponta problemas (estoque, unidade, prazo, pedido repetido) e grava o pedido para conferência. Na tela, a pessoa vê o PDF ao lado dos dados e corrige o que for preciso. A aprovação e o envio ao ERP são a próxima etapa. O plano completo está em [PLANO.md](PLANO.md).

Todos os dados são fictícios.

## Pastas

- `app/`: API, leitura do PDF e extração com IA
- `avaliacao/`: compara a IA com o gabarito
- `banco/`: tabelas e cadastro
- `dados/`: gerador, pedidos em PDF e gabarito
- `telas/`: pedidos, conferência, produtos e clientes, em Next.js
- `testes/`: testes automáticos

## Preparar

1. Crie um banco PostgreSQL chamado `agente_pedidos` e rode nele os arquivos da pasta `banco/`, na ordem dos números.
2. Copie `.env.example` para `.env` e preencha.
3. Instale as dependências:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
npm --prefix telas install
```

## Rodar

A API e as telas rodam ao mesmo tempo, cada uma em um terminal:

```powershell
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8010
```

```powershell
npm --prefix telas run dev
```

Abra http://127.0.0.1:3010. As rotas da API estão em http://127.0.0.1:8010/docs. O sistema ainda não tem login, então use só na sua máquina.

## Testar

Os testes não chamam a IA de verdade:

```powershell
.venv\Scripts\python -m pytest
```

Os testes da API são pulados sem a variável `DATABASE_URL_TESTE`. O banco indicado nela é apagado a cada execução.

A avaliação chama a IA e tem custo. Para um pedido só, passe o começo do nome:

```powershell
.venv\Scripts\python -m avaliacao.avaliar_extracao 01
.venv\Scripts\python -m avaliacao.avaliar_produtos 04
```
