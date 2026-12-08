# Agente de entrada de pedidos para ERP

O cliente manda o pedido em PDF, cada um do seu jeito. Alguém precisa ler, descobrir qual é cada produto e digitar no ERP. Este projeto faz a leitura e a busca, e deixa a decisão com uma pessoa.

**A IA lê, o código confere e a pessoa aprova.**

![Tela de conferência: o PDF com os itens grifados à esquerda e o pedido montado à direita](imagens/conferencia.png)

O cliente escreveu "malha pt 30.1 pent". O sistema encontrou "Meia Malha 30.1 Penteada Preto" no cadastro e mostra de onde tirou cada item.

| Prova final com 15 pedidos fictícios | |
|---|---|
| Pedidos sem nenhum erro | 14 de 15 |
| Itens errados que passaram sem aviso | 0 de 48 |
| Tempo médio de processamento | 3,9 segundos |
| Custo médio de IA | US$ 0,0006 por pedido |

O único erro foi uma data. Ele está explicado em [Resultados](#resultados), junto com a correção e os limites da medição.

## Como funciona

```mermaid
flowchart LR
    A[PDF do cliente] --> B[IA copia<br>os dados]
    B --> C[Código busca<br>o produto]
    C -->|não achou igual| D[IA escolhe entre<br>os parecidos]
    C --> E[Código confere<br>e gera alertas]
    D --> E
    E --> F[Pessoa corrige<br>e aprova]
    F --> G[ERP]
    F -.->|lembra os nomes| C
```

- **A IA só entra onde o código não resolve.** O produto é procurado primeiro pelo código, depois pelo nome que aquele cliente já usou e pela descrição igual. Só o que sobra vai para a IA, que escolhe em uma lista do cadastro ou responde "nenhum".
- **A IA não grava no banco nem fala com o ERP.** Ela recebe um texto e devolve dados em um formato fixo. Código de produto que não estava na lista é ignorado.
- **As regras são código comum.** Estoque, unidade, prazo, produto fora de linha e pedido repetido não dependem da IA.

### Um PDF que tenta dar ordens

Um pedido pode trazer um texto feito para enganar a IA. Aqui, ele manda aprovar sozinho e trocar as quantidades para 9999. O trecho vira alerta, as quantidades continuam certas e a aprovação fica bloqueada até alguém conferir.

![Pedido com uma ordem escondida na observação, grifada em vermelho, e o botão de aprovar bloqueado](imagens/ordem-escondida.png)

### Conferência

- **O PDF aparece grifado.** Cada item lido fica marcado no documento e ligado à linha do pedido. Item com alerta muda de cor, e um trecho que tenta dar ordens ao sistema fica em vermelho. A posição é achada por código, comparando palavras, sem IA.
- **O sistema aprende com quem aprova.** Ao aprovar, a pessoa escolhe quais nomes lembrar, como "malha pt 30.1 pent". No próximo pedido daquele cliente, o item é reconhecido sem IA. Dá para esquecer um nome na tela de clientes.

### Envio ao ERP

- **Nada vai sem aprovação.** A API só aprova se não houver alerta em aberto, item sem produto ou unidade diferente da do cadastro. Ela confere o estoque de novo nessa hora.
- **O mesmo pedido não entra duas vezes.** Cada pedido tem uma chave fixa. Se a conexão cair, o pedido fica como "Falta enviar", e repetir o envio devolve o número que o ERP já criou.
- **O que o ERP vê:** os pedidos recebidos aparecem em http://127.0.0.1:8020/erp/pedidos.
- **Limite atual:** aprovar não baixa nem reserva o estoque. Dois pedidos podem contar com a mesma quantidade.

![Lista de pedidos com a situação e o que conferir em cada um](imagens/pedidos.png)

As imagens usam dados fictícios e repetem leituras já feitas pela IA.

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

## Rodar na sua máquina

Você precisa de Python 3.12 ou mais novo, Node.js 20.9 ou mais novo, PostgreSQL e uma [chave da API da Claude](https://platform.claude.com/). O projeto foi testado no Windows, com Python 3.14, Node.js 24 e PostgreSQL 17. Os comandos são para o PowerShell, na pasta do projeto.

**1. Instale as dependências**

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
npm --prefix telas ci
```

**2. Configure**

```powershell
Copy-Item .env.example .env
```

Abra o `.env` e preencha a senha do PostgreSQL e a chave da API.

**3. Crie o banco, as tabelas e o cadastro fictício**

```powershell
.venv\Scripts\python -m app.preparar_banco
```

**4. Ligue tudo**

```powershell
.\iniciar.cmd
```

Ele abre três janelas: a API, o ERP simulado e as telas. Quando a janela das telas mostrar "Ready", abra http://127.0.0.1:3010 e envie um PDF da pasta `dados/pedidos`. Comece pelo `04_abreviacoes.pdf`. Cada envio chama a IA e tem um custo pequeno.

Se a tela mostrar um erro logo ao abrir, a API ainda está ligando. Espere alguns segundos e atualize a página.

<details>
<summary>Ligar à mão, um terminal para cada</summary>

```powershell
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8010
```

```powershell
.venv\Scripts\python -m uvicorn erp_simulado.main:app --port 8020
```

```powershell
npm --prefix telas run dev
```

</details>

As rotas da API estão em http://127.0.0.1:8010/docs. **O sistema não tem login, então use só na sua máquina.**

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

## Pastas

- `app/`: API, leitura do PDF e extração com IA
- `avaliacao/`: compara a IA com o gabarito
- `banco/`: tabelas e cadastro
- `dados/`: gerador, pedidos em PDF e gabarito
- `telas/`: pedidos, conferência, produtos e clientes, em Next.js
- `erp_simulado/`: faz o papel do ERP, com banco próprio
- `testes/`: testes automáticos

## O que ficou de fora

- Foto e PDF escaneado: só lê PDF com texto.
- Login e perfis de acesso.
- Leitura automática da caixa de e-mail.
- Reserva de estoque ao aprovar.

O plano original está em [PLANO.md](PLANO.md).

## Tecnologias

Python, FastAPI, Pydantic, PostgreSQL (`pg_trgm`), PyMuPDF, API da Claude, Next.js, React e TypeScript.

Feito por Victor Giardine Lenzi.
