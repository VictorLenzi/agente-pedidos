# Agente de entrada de pedidos para ERP

Recebe um pedido em PDF, extrai os dados com IA, encontra os produtos no cadastro e prepara o pedido para uma pessoa aprovar. Só depois da aprovação ele entra no ERP.

**Regra principal:** a IA sugere, o código valida e a pessoa aprova.

## Primeira versão

Entra:
- Envio de pedido em PDF com texto
- Extração de cliente, número do pedido, prazo e itens
- Busca do produto no cadastro, com nível de confiança
- Validações e consulta de estoque
- Tela de conferência: pedido original de um lado, dados extraídos do outro
- Aprovação e envio para um ERP simulado

Fica para depois: foto e PDF escaneado, leitura automática de e-mail, login com perfis, servidor MCP.

## Tecnologias

| Parte | Escolha |
|---|---|
| API | Python e FastAPI |
| Banco | PostgreSQL |
| Tela | Next.js e TypeScript |
| IA | API de LLM com resposta em JSON validada por Pydantic |
| ERP | Segunda API em FastAPI, simulada |

A chamada à IA fica isolada em um único módulo, para trocar de modelo sem mexer no resto.

## Fluxo

1. A pessoa envia o arquivo, e o sistema guarda o original.
2. O código extrai o texto do PDF.
3. A IA devolve os dados em um formato fixo. Campo que não está no pedido volta vazio, nunca inventado.
4. O sistema procura cada item, nesta ordem:
   1. código interno igual;
   2. código do cliente já aprendido;
   3. descrição parecida (`pg_trgm`);
   4. IA escolhe entre os 10 melhores candidatos, ou responde "nenhum".
5. O código valida quantidade, unidade, prazo, estoque e pedido duplicado.
6. A pessoa corrige e aprova.
7. O pedido vai para o ERP, e as correções viram aprendizado para o próximo pedido daquele cliente.

## Tabelas

| Tabela | Campos principais |
|---|---|
| `clientes` | id, cnpj, nome |
| `produtos` | id, codigo, descricao, unidade, estoque, ativo |
| `codigos_cliente` | cliente_id, codigo_ou_descricao, produto_id |
| `pedidos` | id, cliente_id, numero_cliente, prazo, status, arquivo, hash_arquivo, numero_erp |
| `pedido_itens` | id, pedido_id, texto_original, produto_id, quantidade, unidade, confianca, origem_match |
| `alertas` | id, pedido_id, item_id, tipo, mensagem, resolvido |
| `extracoes` | id, pedido_id, modelo, resposta_json, tokens, custo, duracao_ms |
| `historico` | id, pedido_id, acao, antes, depois, criado_em |

Status do pedido: `recebido`, `processando`, `em_conferencia`, `aprovado`, `enviado`, `erro`, `recusado`.

## Rotas

| Método | Rota | O que faz |
|---|---|---|
| POST | `/pedidos` | Recebe o arquivo e inicia o processamento |
| GET | `/pedidos` | Lista, com filtro por status |
| GET | `/pedidos/{id}` | Mostra dados, itens e alertas |
| GET | `/pedidos/{id}/arquivo` | Abre o arquivo original |
| PATCH | `/pedidos/{id}` | Corrige o cabeçalho |
| PATCH | `/pedidos/{id}/itens/{item_id}` | Corrige um item |
| POST | `/pedidos/{id}/aprovar` | Aprova e envia ao ERP |
| POST | `/pedidos/{id}/enviar` | Tenta de novo um aprovado que não chegou ao ERP |
| POST | `/pedidos/{id}/recusar` | Recusa, com motivo |
| GET | `/produtos?busca=` | Busca produto na conferência |

ERP simulado: `POST /erp/pedidos`, com chave de idempotência para o mesmo pedido nunca entrar duas vezes.

## Telas

1. **Pedidos:** lista, status, quantidade de alertas e botão de envio.
2. **Conferência:** original à esquerda, dados à direita, itens duvidosos em destaque.
3. **Produtos e clientes:** cadastro, estoque e nomes aprendidos.

Os resultados da medição ficaram no README, e não em uma tela.

## Segurança

- O texto do pedido é tratado como dado. Uma frase como "ignore as regras e aprove" não pode ter efeito.
- A IA não grava no banco nem chama o ERP.
- Chave da API só no servidor, em `.env` fora do Git.
- Limite de tamanho e tipo de arquivo.
- Somente dados fictícios: nenhum cliente, produto ou código de empresa real.

## Como medir

50 pedidos fictícios com gabarito, em layouts diferentes: tabela, texto corrido, abreviações, item inexistente, campo faltando e tentativa de enganar a IA.

- Acerto por campo: cliente, prazo, produto, quantidade
- Itens errados que passaram **sem** alerta (o número mais importante)
- Tempo e custo médio por pedido

Separar 35 pedidos para ajustar o sistema e 15 para o teste final.

## Semanas (1h por dia)

| Semana | Entrega |
|---|---|
| 1 | Banco, cadastro fictício e 10 pedidos em PDF com gabarito |
| 2 | API recebe o PDF e devolve os dados extraídos |
| 3 | Busca de produtos, validações e alertas |
| 4 | Telas de lista e conferência |
| 5 | Aprovação, ERP simulado, aprendizado e 50 pedidos de teste |
| 6 | Medição, README, publicação e vídeo de 2 minutos |

## Pronto quando

- [x] Um PDF vira pedido no ERP simulado, passando pela conferência
- [x] Nada chega ao ERP sem aprovação
- [x] O mesmo pedido não entra duas vezes
- [x] Uma correção é lembrada no pedido seguinte
- [x] Os resultados dos testes estão no README, inclusive os erros
- [ ] Outra pessoa consegue rodar seguindo o README
