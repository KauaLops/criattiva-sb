# Criattiva.sb

Loja virtual e painel administrativo com API em **Python/FastAPI** e PostgreSQL. A loja e o painel usam endpoints da mesma API; os dados de catálogo, conteúdo, pedidos, clientes, avaliações e configurações ficam no PostgreSQL.

## Requisitos

- Python 3.11 ou superior
- PostgreSQL 14 ou superior
- `pg_dump` no PATH para gerar backups

## Instalação local no Windows

1. Instale e inicie o PostgreSQL. Crie um banco vazio chamado `criattiva_sb`.
2. Copie `.env.example` para `.env` e ajuste `DATABASE_URL` e `SESSION_SECRET`:

   ```powershell
   Copy-Item .env.example .env
   ```

3. Crie e ative um ambiente virtual, depois instale os pacotes:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

4. Crie as tabelas e configurações iniciais:

   ```powershell
   python scripts/migrate.py
   ```

5. Crie o primeiro administrador principal:

   ```powershell
   python scripts/create_admin.py
   ```

   Se o administrador já existir e você não souber a senha, redefina-a com `python scripts/reset_admin_password.py`. O comando pede o e-mail e a nova senha no terminal sem exibir a senha digitada.

6. Inicie o servidor local:

   ```powershell
   python -m uvicorn app.main:app --reload --port 3000
   ```

Abra `http://localhost:3000` para a loja e `http://localhost:3000/admin` para o painel. O cadastro público não cria administradores. O primeiro acesso principal só é criado pelo comando de configuração inicial.

## Verificação da API

- `GET /api/v1/health` confirma que o processo da API está respondendo. Não depende do banco de dados.
- `GET /api/v1/ready` verifica também a conexão com o PostgreSQL. Retorna HTTP `503` enquanto o banco estiver indisponível.

Esses endereços podem ser usados em verificações de disponibilidade durante a demonstração ou na hospedagem. Eles informam apenas o estado geral e não exibem credenciais nem detalhes da conexão.

## Logs e compressão

- Cada requisição recebe um identificador, devolvido no cabeçalho `X-Request-ID`. Se um proxy já enviar esse cabeçalho com um valor seguro, ele é reaproveitado. Erros internos (HTTP 500) também devolvem o identificador em `requestId`, para achar o problema nos logs.
- A API registra uma linha por requisição, com método, rota, status, tempo em milissegundos e IP. Arquivos estáticos ficam de fora. Dados do corpo, senhas e tokens nunca são registrados.
- `LOG_FORMAT=json` grava uma linha JSON por evento e é o padrão em produção. `LOG_FORMAT=text` é mais fácil de ler no computador e é o padrão fora de produção. `LOG_LEVEL` define o nível mínimo (padrão `INFO`).
- Em produção, inicie o Uvicorn com `--no-access-log`, porque a própria API já registra cada requisição em JSON.
- Páginas, estilos, scripts e respostas da API com mais de 1 KB são enviados comprimidos com gzip quando o navegador aceita. As respostas de login e de dados da sessão, que levam o token CSRF, nunca são comprimidas. Isso evita ataques do tipo BREACH.

## Versões da API e documentação das rotas

- A API atual fica em `/api/v1/...`, e o site e o painel já usam esse prefixo.
- O prefixo antigo `/api/...` continua respondendo igual, para não quebrar páginas abertas ou integrações antigas. Essas respostas trazem os cabeçalhos `Deprecation: true` e `Link` apontando para a rota em `/api/v1`. Uma futura versão incompatível ganharia `/api/v2`, sem mexer na v1.
- [docs/API.md](docs/API.md) lista todas as rotas, com método, tipo de acesso e descrição. O arquivo é gerado a partir do código com `python scripts/export_api_docs.py`, e um teste falha se ele ficar desatualizado.
- A documentação interativa (Swagger) fica em `/api/v1/docs` e o esquema OpenAPI em `/api/v1/openapi.json`. Ficam ligados fora de produção. Em produção ficam desligados, a menos que `API_DOCS=true` esteja no `.env`.

## Listagens do painel

`GET /api/v1/admin/{seção}` (por exemplo `orders`, `products`, `reviews`) aceita paginação, busca e filtros:

| Parâmetro | Uso |
| --- | --- |
| `page` | Página desejada, a partir de 1. Sem `page`, a resposta continua sendo a lista simples de até 500 registros. |
| `per_page` | Itens por página (padrão 20, máximo 100). |
| `q` | Busca por texto nos campos principais da seção (até 100 caracteres). |
| filtros | `orders`: `status`, `payment_status`; `products`: `active`, `featured`, `category_id`; `categories` e `banners`: `active`; `news` e `pages`: `status`; `quote_requests`: `status`; `reviews`: `approved`. |

Com `page`, a resposta é `{"items": [...], "total": 45, "page": 1, "per_page": 20, "pages": 3}`. Valores inválidos retornam HTTP 400 com a mensagem em `error`. Os campos pesquisados e os filtros de cada seção ficam em `RESOURCE_LISTING`, em `app/core/constants.py`.

## Organização do backend

A visão geral das camadas, do caminho de uma requisição, dos dados e da segurança está em [Arquitetura](docs/ARQUITETURA.md).

- `app/main.py` configura o FastAPI, ciclo de vida do banco, cabeçalhos, tratamento de erros e arquivos estáticos.
- `app/api/routes/auth.py` concentra login, sessões e redefinição de senha.
- `app/api/routes/admin.py` reúne dashboard, equipe administrativa, configurações, clientes e pedidos.
- `app/api/routes/resources.py` recebe as rotas do CRUD do painel, lixeira e envio de imagens; as regras ficam em `app/services/admin_resources.py` e o SQL em `app/repositories/admin_resources.py`.
- `app/api/routes/storefront.py` contém os endpoints públicos da loja.
- `app/api/routes/web.py` serve as páginas HTML.
- `public/` guarda o front-end: `html/` com as páginas, `css/` com os estilos, `js/` com os scripts e `assets/` com as imagens. Os scripts da loja ficam em `js/store/` e os do painel em `js/admin/`, divididos por assunto (por exemplo `cart.js`, `checkout.js`, `resources.js`, `settings.js`). São scripts comuns, carregados em ordem pelo HTML, e o `main.js` de cada pasta vem por último e liga os eventos. A formatação segue o `.prettierrc.json` e pode ser aplicada com `npx prettier --write public/js`. As páginas são servidas por `web.py` em `/`, `/admin`, `/novidades` e `/pagina/{slug}`; os arquivos ficam em `/css/...`, `/js/...` e `/assets/...`.
- `app/core/` guarda configurações, constantes e dependências compartilhadas.
- `app/services/` reúne as regras de negócio (por exemplo `checkout.py`, que cria pedidos), auditoria, limite de tentativas, autenticação administrativa e normalização de registros. Os serviços não dependem do FastAPI: erros de regra são `DomainError` (`app/core/errors.py`), convertidos em resposta HTTP pelo tratador global em `main.py`.
- `app/repositories/` concentra o SQL de cada área (pedidos, configurações, auditoria, CRUD do painel e contas de clientes), e `app/schemas/` guarda os DTOs que validam os dados recebidos (como `CheckoutRequest`, `ListQuery` e `RegisterRequest`). As rotas em `app/api/routes/` só recebem a requisição, conferem a permissão, chamam o serviço e devolvem a resposta. As demais áreas serão migradas para esse padrão aos poucos.
- As contas de clientes ficam em `app/services/customer_accounts.py` (cadastro, confirmação por código, login, Google e redefinição de senha); o envio dos códigos por SMTP fica em `app/services/customer_email.py`.
- `app/db.py` configura o pool de conexões; `app/security.py` trata permissões, senhas e sessões.
- As validações comerciais estão centralizadas em `app/services/business_rules.py` e documentadas em [Regras de negócio](docs/REGRAS_DE_NEGOCIO.md).

## Segurança e operação

- O painel usa sessões armazenadas no PostgreSQL, cookie `HttpOnly` e `SameSite=Strict`, além de validação CSRF nas operações de escrita.
- Para comprar na loja, o cliente precisa entrar ou criar uma conta. O cadastro por e-mail só libera compras após confirmar um código enviado por SMTP; o acesso com Google usa `GOOGLE_CLIENT_ID` e pode exibir a foto de perfil do Google. O login permite redefinir a senha por um código enviado por e-mail.
- O código verifica as permissões no backend para administrador principal, conteúdo e vendas.
- Senhas são armazenadas com bcrypt. Defina `APP_ENV=production`, HTTPS e um `SESSION_SECRET` aleatório com pelo menos 32 caracteres na hospedagem.
- Recuperação por e-mail exige configuração SMTP no `.env`. Sem SMTP, o formulário não envia o link.
- O cadastro por e-mail e a recuperação de senha enviam códigos de confirmação e exigem `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER` e `SMTP_PASS`. Para testar com Gmail, use `smtp.gmail.com`, porta `587`, STARTTLS (`SMTP_SECURE=false`), o endereço remetente em `SMTP_USER` e uma senha de app em `SMTP_PASS`; `SMTP_FROM` pode ficar vazio para usar o remetente autenticado. A senha de app exige a verificação em duas etapas da Conta Google e não deve ser a senha normal da conta. Consulte [como criar senhas de app](https://support.google.com/accounts/answer/185833) e as [configurações SMTP do Gmail](https://support.google.com/mail/answer/7104828).
- Para habilitar o botão do Google, crie um OAuth Client ID do tipo Web e configure `GOOGLE_CLIENT_ID`; adicione a origem da loja às origens autorizadas no Google Cloud (por exemplo, `http://localhost:3000` no desenvolvimento e o domínio HTTPS da loja em produção).
- A configuração inicial habilita logs de atividade e exclusão lógica para registros que podem ser restaurados pela lixeira.

## Funcionalidades

O painel administra produtos, categorias, novidades e agendamentos, banners, páginas, menu, identidade visual, informações comerciais, SEO, formas de pagamento e entrega, políticas versionadas, clientes, pedidos, orçamentos, avaliações e acessos administrativos. Os formulários para menu, imagens e opções de personalização não exigem edição de arquivos do projeto.

Imagens JPG, PNG, WebP e GIF de até 8 MB são guardadas em `uploads/`. Em produção, mantenha esse diretório em armazenamento persistente e inclua os arquivos no seu plano de backup.

Para atualizar um banco existente com as correções de slug das novidades, as opções padrão de pagamento e a separação das listas de pagamento e entrega, pare o servidor, ative o ambiente virtual e execute `python scripts/migrate.py`; depois, inicie o servidor novamente. O mesmo comando cria as tabelas de contas e sessões, além dos dados de perfil e recuperação de senha dos clientes. Links de capa precisam apontar diretamente para um arquivo de imagem. Se um link copiado de uma busca do Google não mostrar a prévia, use **Enviar arquivo** para escolher a imagem no computador.

## Pedidos e pagamentos

A loja envia pedidos para a API. O servidor confere preço, estoque e opções de personalização antes de gravar o pedido e atualizar o estoque. As formas de pagamento e entrega podem ser configuradas no painel. Em **Configurações → Modalidades de entrega**, confira o CEP de origem da loja (Serra Branca: 58580-000) e mantenha as opções **Entrega a domicílio** e **Busca na Loja**. A busca na loja não tem frete; a entrega na mesma cidade custa R$ 2,00 por pedido. Para outras cidades, o sistema estima a distância entre os CEPs: até 40 km estimados, o frete é R$ 8,00; acima disso, acrescenta R$ 0,50 por km excedente. A distância é aproximada e depende da localização disponível para cada CEP.

### Cartão pelo Mercado Pago

Com `MERCADOPAGO_PUBLIC_KEY` e `MERCADOPAGO_ACCESS_TOKEN` no `.env`, quem escolhe **Cartão** paga na hora: depois de confirmar o pedido, aparece o formulário seguro do Mercado Pago (Card Payment Brick). Os campos do cartão são do Mercado Pago; a loja recebe só um token de uso único e cobra o total do pedido gravado no banco. Aprovado, o pedido passa de **Aguardando pagamento** para **Recebido** e fica como **pago**. Recusado, o cliente vê o motivo e pode tentar outro cartão. Sem as chaves, o cartão continua sendo combinado com a loja, como antes.

**Pix automático.** Com só o `MERCADOPAGO_ACCESS_TOKEN` no `.env`, o Pix passa a ser gerado no Mercado Pago com o valor exato do pedido (vale 24 horas). O pedido fica em **Aguardando pagamento** e, quando o Pix cai, o webhook muda para **Recebido** e **pago**, sem ninguém precisar conferir no banco. Se o Pix vencer sem pagamento, o pedido é cancelado e o estoque volta. Se o Mercado Pago estiver fora do ar, a loja usa o Pix estático do painel (confirmação manual), quando ele estiver configurado. A conta do Mercado Pago precisa ter uma chave Pix cadastrada.

**Webhook.** Cadastre no painel do Mercado Pago (Suas integrações → sua aplicação → Webhooks → Configurar notificações, evento **Pagamentos**) a URL de produção `https://SEU-DOMINIO/api/v1/payments/mercadopago/webhook` e copie a assinatura secreta para `MERCADOPAGO_WEBHOOK_SECRET`. A loja confere a assinatura (`x-signature`), consulta o pagamento na API com o Access Token e só então muda o pedido e grava o histórico em `order_events`. Notificações repetidas não duplicam nada. O botão **Simular** do painel recebe resposta 200 (o id de exemplo não existe na loja, então nada muda). Um pedido com cartão que ficar sem pagamento continua reservando o estoque até a equipe cancelá-lo no painel.

Para testar sem dinheiro de verdade, use as credenciais de teste e os [cartões de teste do Mercado Pago](https://www.mercadopago.com.br/developers/pt/docs/checkout-bricks/additional-content/your-integrations/test/cards).

Para oferecer Pix, acesse **Configurações → Formas de pagamento** e informe a chave Pix da loja, o nome do recebedor e a cidade da conta. Depois que o cliente enviar o pedido, a loja gera um QR Code e um código Pix copia e cola com o valor exato, incluindo o frete. O pedido aparece no painel como recebido e com pagamento pendente; a equipe confirma o pagamento manualmente no painel. Sem os três dados (chave, nome do recebedor e cidade) preenchidos e válidos, a opção Pix não aparece na loja e é recusada no checkout.

## Implantação com Docker

O `Dockerfile` da raiz gera a imagem de produção: um único processo Uvicorn, com usuário sem privilégios, `APP_ENV=production` e verificação de saúde em `/api/v1/health`. Para construir e rodar:

```bash
docker build -t criattiva-sb:$(git rev-parse --short HEAD) .
docker run --rm --env-file .env.producao criattiva-sb:TAG python scripts/migrate.py
docker run -d --name criattiva --env-file .env.producao -p 127.0.0.1:3000:3000 -v criattiva-uploads:/app/uploads criattiva-sb:TAG
```

O [guia de implantação](docs/DEPLOY.md) explica as variáveis de produção, o HTTPS, a atualização de versão, o rollback e o backup do banco e das imagens.

## Hospedagem atrás de proxy

O limite de tentativas (login, cadastro, pedidos, avaliações etc.) conta por IP. Se a API roda atrás de um proxy reverso ou de uma plataforma de hospedagem, o Uvicorn precisa confiar no proxy para enxergar o IP real do cliente; senão todos os clientes dividem o mesmo limite. Informe os IPs do proxy:

```powershell
python -m uvicorn app.main:app --port 3000 --proxy-headers --forwarded-allow-ips="IP_DO_PROXY"
```

Use `--forwarded-allow-ips="*"` apenas quando a API não puder ser acessada diretamente, só pelo proxy. A contagem fica na memória de cada processo: com vários workers, cada um conta separado.

## Testes

Os testes usam um banco PostgreSQL próprio, que é apagado e recriado a cada execução. **Nunca aponte para o banco da loja nem para o Supabase.**

```powershell
createdb criattiva_sb_test
$env:TEST_DATABASE_URL="postgresql://postgres:SUA_SENHA@localhost:5432/criattiva_sb_test"
python -m pip install -r requirements-dev.txt
python -m pytest
```

Sem `TEST_DATABASE_URL`, os testes que precisam do banco são pulados e só os testes de regras rodam.

### Testes no navegador

`tests/e2e/` abre a loja e o painel num Chromium de verdade, com o Playwright. Esses testes:

- fazem uma compra completa, do carrinho até o login e o pedido gravado;
- criam um produto pelo formulário do painel;
- usam a paginação e os filtros de pedidos;
- conferem o uso pelo teclado: Esc fecha janelas, o foco volta ao botão que abriu e existe o link "Pular para o conteúdo";
- rodam o axe-core nas páginas, com as regras WCAG 2.1 A e AA, e falham se houver problema de acessibilidade, como contraste, rótulos ou marcos da página;
- falham também se aparecer qualquer erro de JavaScript.

Para rodá-los, instale o navegador uma vez:

```powershell
python -m playwright install chromium
python -m pytest
```

Sem o Chromium instalado, esses testes são pulados. Para usar um Chrome que já está no computador, defina `E2E_BROWSER` com o caminho do executável.

## Migrações do banco

`python scripts/migrate.py` aplica, em ordem, os arquivos de `db/migrations/` que ainda não rodaram nesse banco. Cada um roda uma única vez, dentro de uma transação, e fica registrado na tabela `schema_migrations`. Se um arquivo falhar, nada dele fica aplicado. Para ver a situação sem alterar nada, use `python scripts/migrate.py --status`.

Para mudar o banco, crie um arquivo novo com o próximo número (por exemplo `005_adiciona_cupons.sql`). **Não edite uma migração que já foi aplicada**: ela não roda de novo, e o script avisa que o arquivo mudou. Na primeira execução num banco antigo, sem `schema_migrations`, os arquivos 001 a 004 são aplicados de novo e registrados; eles são idempotentes, então isso não altera os dados.

## Backup do banco

Execute `python scripts/backup.py` para gerar um dump PostgreSQL em `backups/`. Agende esse comando no ambiente de hospedagem e copie os arquivos para um destino separado. A ferramenta `pg_dump` precisa estar instalada.

## Comandos principais

- `python -m uvicorn app.main:app --reload --port 3000` — servidor local.
- `python scripts/migrate.py` — prepara banco e conteúdo inicial.
- `python scripts/create_admin.py` — cria o primeiro administrador principal.
- `python scripts/reset_admin_password.py` — redefine a senha do administrador principal existente e encerra as sessões abertas.
- `python scripts/backup.py` — gera um dump do banco.

## Materiais da segunda entrega

Os requisitos RF/RNF, relatório de reuniões, protótipo vetorial e backlog acadêmico estão em [docs/segunda-entrega](docs/segunda-entrega/LEIA-ME.md).

As orientações para colaborar com o projeto estão em [CONTRIBUTING.md](CONTRIBUTING.md).
