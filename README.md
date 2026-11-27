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

- `GET /api/health` confirma que o processo da API está respondendo. Não depende do banco de dados.
- `GET /api/ready` verifica também a conexão com o PostgreSQL. Retorna HTTP `503` enquanto o banco estiver indisponível.

Esses endereços podem ser usados em verificações de disponibilidade durante a demonstração ou na hospedagem. Eles informam apenas o estado geral e não exibem credenciais nem detalhes da conexão.

## Organização do backend

- `app/main.py` configura o FastAPI, ciclo de vida do banco, cabeçalhos, tratamento de erros e arquivos estáticos.
- `app/api/routes/auth.py` concentra login, sessões e redefinição de senha.
- `app/api/routes/admin.py` reúne dashboard, equipe administrativa, configurações, clientes e pedidos.
- `app/api/routes/resources.py` trata CRUD do painel, lixeira e envio de imagens.
- `app/api/routes/storefront.py` contém os endpoints públicos da loja.
- `app/api/routes/web.py` serve as páginas HTML.
- `app/core/` guarda configurações, constantes e dependências compartilhadas.
- `app/services/` reúne auditoria, limite de tentativas, autenticação administrativa e normalização de registros.
- `app/db.py` configura o pool de conexões; `app/security.py` trata permissões, senhas e sessões.
- As validações comerciais estão centralizadas em `app/services/business_rules.py` e documentadas em [Regras de negócio](docs/REGRAS_DE_NEGOCIO.md).

## Segurança e operação

- O painel usa sessões armazenadas no PostgreSQL, cookie `HttpOnly` e `SameSite=Strict`, além de validação CSRF nas operações de escrita.
- Para comprar na loja, o cliente precisa entrar ou criar uma conta. O cadastro por e-mail só libera compras após confirmar um código enviado por SMTP; o acesso com Google usa `GOOGLE_CLIENT_ID` e pode exibir a foto de perfil do Google. O login permite redefinir a senha por um código enviado por e-mail.
- O código verifica as permissões no backend para administrador principal, conteúdo e vendas.
- Senhas são armazenadas com bcrypt. Defina `APP_ENV=production`, HTTPS e um `SESSION_SECRET` aleatório com pelo menos 32 caracteres na hospedagem.
- Recuperação por e-mail exige configuração SMTP no `.env`. Sem SMTP, o formulário não envia o link.
- O cadastro e a recuperação de senha de clientes exigem `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS` e `SMTP_FROM`. Para habilitar o botão do Google, crie um OAuth Client ID do tipo Web e configure `GOOGLE_CLIENT_ID`; adicione a origem da loja às origens autorizadas no Google Cloud (por exemplo, `http://localhost:3000` no desenvolvimento e o domínio HTTPS da loja em produção).
- A configuração inicial habilita logs de atividade e exclusão lógica para registros que podem ser restaurados pela lixeira.

## Funcionalidades

O painel administra produtos, categorias, novidades e agendamentos, banners, páginas, menu, identidade visual, informações comerciais, SEO, formas de pagamento e entrega, políticas versionadas, clientes, pedidos, orçamentos, avaliações e acessos administrativos. Os formulários para menu, imagens e opções de personalização não exigem edição de arquivos do projeto.

Imagens JPG, PNG, WebP e GIF de até 8 MB são guardadas em `uploads/`. Em produção, mantenha esse diretório em armazenamento persistente e inclua os arquivos no seu plano de backup.

Para atualizar um banco existente com as correções de slug das novidades, as opções padrão de pagamento e a separação das listas de pagamento e entrega, pare o servidor, ative o ambiente virtual e execute `python scripts/migrate.py`; depois, inicie o servidor novamente. O mesmo comando cria as tabelas de contas e sessões, além dos dados de perfil e recuperação de senha dos clientes. Links de capa precisam apontar diretamente para um arquivo de imagem. Se um link copiado de uma busca do Google não mostrar a prévia, use **Enviar arquivo** para escolher a imagem no computador.

## Pedidos e pagamentos

A loja envia pedidos para a API. O servidor confere preço, estoque e opções de personalização antes de gravar o pedido e atualizar o estoque. As formas de pagamento e entrega podem ser configuradas no painel. Em **Configurações → Modalidades de entrega**, confira o CEP de origem da loja (Serra Branca: 58580-000) e mantenha as opções **Entrega a domicílio** e **Busca na Loja**. A busca na loja não tem frete; a entrega na mesma cidade custa R$ 2,00 por pedido. Para outras cidades, o sistema estima a distância entre os CEPs: até 40 km estimados, o frete é R$ 8,00; acima disso, acrescenta R$ 0,50 por km excedente. A distância é aproximada e depende da localização disponível para cada CEP.

Para oferecer Pix, acesse **Configurações → Formas de pagamento** e informe a chave Pix da loja, o nome do recebedor e a cidade da conta. Depois que o cliente enviar o pedido, a loja gera um QR Code e um código Pix copia e cola com o valor exato, incluindo o frete. O pedido aparece no painel como recebido e com pagamento pendente; a equipe confirma o pagamento manualmente no painel.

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

O roteiro sugerido para a apresentação está em [docs/segunda-entrega/ROTEIRO_VIDEO_DEMONSTRACAO.md](docs/segunda-entrega/ROTEIRO_VIDEO_DEMONSTRACAO.md). As orientações para contribuir estão em [CONTRIBUTING.md](CONTRIBUTING.md).
