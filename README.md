# Agente de entrada de pedidos para ERP

Lê pedidos de compra em PDF com IA, encontra os produtos no cadastro e prepara tudo para uma pessoa aprovar antes de entrar no ERP.

**Em desenvolvimento.** Hoje a API recebe o PDF, extrai os dados com IA, encontra os produtos no cadastro, aponta problemas (estoque, unidade, prazo, pedido repetido) e grava o pedido para conferência. Na tela, a pessoa vê o PDF ao lado dos dados, corrige o que for preciso e aprova. Só então o pedido vai para um ERP simulado. O plano completo está em [PLANO.md](PLANO.md).

Todos os dados são fictícios.

## Resultados

Medição de 08/12/2026, com o modelo `claude-haiku-5-5` e pedidos **fictícios**, uma rodada por grupo, antes da correção descrita abaixo:

| | Ajuste (35 pedidos) | Prova final (15 pedidos) |
|---|---|---|
| Pedidos sem nenhum erro | 35 | 14 |
| Cliente | 35/35 | 15/15 |
| Número do pedido | 35/35 | 15/15 |
| Prazo | 35/35 | **14/15** |
| Produto | 83/83 | 48/48 |
| Quantidade | 83/83 | 48/48 |
| Unidade | 83/83 | 48/48 |
| Alertas esperados que apareceram | 23/23 | 10/10 |
| Alertas a mais | 0 | 1 |
| **Itens errados que passaram sem aviso** | **0** | **0** |
| Tempo médio de processamento | 3,2 s | 3,9 s |
| Custo médio de IA | US$ 0,00047 | US$ 0,00058 |

**O erro:** no pedido 40, o prazo "12/02" foi lido como 2 de dezembro, e não 12 de fevereiro. O sistema avisou porque essa data já tinha passado. Se a data trocada caísse no futuro, nenhum alerta apareceria, e só a pessoa na conferência poderia perceber.

**A correção:** a IA agora só copia a data como está escrita. O código confere se ela está mesmo no pedido e converte, sempre com o dia antes do mês. Se não for uma data clara, como "em 30 dias", o sistema pede para a pessoa preencher.

Para medir a correção, foram criados 10 pedidos novos só com datas fáceis de trocar:

| | Prazos certos |
|---|---|
| Antes, em 3 rodadas | 27/30 |
| Depois, em 4 rodadas | 40/40 |

Ao repetir os 35 pedidos de ajuste depois dessa mudança, a IA leu "pçs" e "peças" como unidade desconhecida em 2 itens. O sistema avisou nos dois. A instrução sobre unidades ficou mais clara, e a rodada seguinte voltou a 35 de 35.

A prova final não foi refeita: depois de mostrar o erro, ela deixou de ser uma prova. Uma nova prova precisa de pedidos novos.

**Como ler estes números:**

- São poucos pedidos, e a IA pode responder diferente em outra rodada.
- Os pedidos e o gabarito foram criados junto com o sistema. Pedidos de clientes reais podem trazer dificuldades que não estão aqui.
- A linha de itens sem aviso conta produto, quantidade e unidade. O prazo é medido à parte.

Os resultados por pedido estão em [avaliacao/resultados](avaliacao/resultados).

## Pastas

- `app/`: API, leitura do PDF e extração com IA
- `avaliacao/`: compara a IA com o gabarito
- `banco/`: tabelas e cadastro
- `dados/`: gerador, pedidos em PDF e gabarito
- `telas/`: pedidos, conferência, produtos e clientes, em Next.js
- `erp_simulado/`: faz o papel do ERP, com banco próprio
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

No Windows, abra `iniciar.cmd`. Ele liga a API, o ERP simulado e as telas. Para ligar à mão, use um terminal para cada:

```powershell
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8010
```

```powershell
.venv\Scripts\python -m uvicorn erp_simulado.main:app --port 8020
```

```powershell
npm --prefix telas run dev
```

Abra http://127.0.0.1:3010. As rotas da API estão em http://127.0.0.1:8010/docs. O sistema ainda não tem login, então use só na sua máquina.

## Conferência

- **O PDF aparece grifado.** Cada item lido fica marcado no documento e ligado à linha do pedido. Item com alerta muda de cor, e um trecho que tenta dar ordens ao sistema fica em vermelho. A posição é achada por código, comparando palavras, sem IA.
- **O sistema aprende com quem aprova.** Ao aprovar, a pessoa escolhe quais nomes lembrar, como "malha pt 30.1 pent". No próximo pedido daquele cliente, o item é reconhecido sem IA. Dá para esquecer um nome na tela de clientes.

## Envio ao ERP

- **Nada vai sem aprovação.** A API só aprova se não houver alerta em aberto, item sem produto ou unidade diferente da do cadastro. Ela confere o estoque de novo nessa hora.
- **O mesmo pedido não entra duas vezes.** Cada pedido tem uma chave fixa. Se a conexão cair, o pedido fica como "Falta enviar", e repetir o envio devolve o número que o ERP já criou.
- **O que o ERP vê:** os pedidos recebidos aparecem em http://127.0.0.1:8020/erp/pedidos.
- **Limite atual:** aprovar não baixa nem reserva o estoque. Dois pedidos podem contar com a mesma quantidade.

## Testar

Os testes não chamam a IA de verdade:

```powershell
.venv\Scripts\python -m pytest
```

Os testes da API são pulados sem a variável `DATABASE_URL_TESTE`. O banco indicado nela é apagado a cada execução.

## Medir

São 60 pedidos fictícios com gabarito: 35 para ajustar o sistema (`ajuste`), 15 da prova final (`final`) e 10 só com datas (`datas`). A medição envia cada PDF para a API de verdade, em um espaço separado do banco, e compara o resultado com o gabarito.

**Chama a IA e tem custo.**

```powershell
.venv\Scripts\python -m avaliacao.avaliar_tudo ajuste
```

O número mais importante é o de itens errados que passaram sem aviso: produto, quantidade ou unidade errados, sem alerta naquele item e sem a IA dizer que ficou em dúvida. O resultado completo fica em `avaliacao/resultados/`.

Para medir um pedido só, passe o começo do nome, como `ajuste 14`. Para olhar uma parte de cada vez, há `avaliacao.avaliar_extracao` e `avaliacao.avaliar_produtos`.
