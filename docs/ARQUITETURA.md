# Arquitetura

A Criattiva.sb é um monólito: um único processo FastAPI serve a API, a loja e o painel administrativo, e guarda os dados num PostgreSQL. Não há framework de front-end nem etapa de build: o navegador recebe HTML, CSS e JavaScript prontos de `public/`.

```mermaid
flowchart LR
    N[Navegador<br/>loja e painel] -- HTTPS --> P[Proxy / plataforma<br/>TLS]
    P -- HTTP --> A[FastAPI + Uvicorn<br/>app/main.py]
    A --> DB[(PostgreSQL<br/>Supabase)]
    A --> U[/uploads/<br/>imagens do painel/]
    A -- SMTP --> E[Gmail<br/>códigos por e-mail]
    N -- Google Identity --> G[Google]
    A -- valida o token --> G
```

## Camadas do backend

Cada requisição da API passa pelas camadas de cima para baixo, e cada uma só conhece a de baixo:

| Camada | Pasta | Responsabilidade |
| --- | --- | --- |
| Rotas | `app/api/routes/` | Recebem a requisição, conferem sessão, permissão e CSRF, chamam o serviço e devolvem a resposta. |
| DTOs | `app/schemas/` | Modelos Pydantic que validam e normalizam o que chega (por exemplo `CheckoutRequest`, `ListQuery`, `RegisterRequest`). |
| Serviços | `app/services/` | Regras de negócio. Não dependem do FastAPI: um erro de regra é um `DomainError` (`app/core/errors.py`). |
| Repositórios | `app/repositories/` | Todo o SQL de cada área, com parâmetros (`%s`), nunca com texto concatenado. |
| Infraestrutura | `app/db.py`, `app/core/`, `app/security.py` | Pool de conexões, configuração, logs, compressão, senhas, sessões e permissões. |

O checkout, o CRUD do painel e as contas de clientes já seguem todas as camadas. As rotas de `admin.py`, `auth.py` e `storefront.py` ainda têm SQL próprio e serão migradas para repositórios aos poucos, sem mudar o contrato da API.

### Caminho de uma requisição

O último middleware registrado é o mais externo. A ordem, de fora para dentro, é:

1. `request_context` (`app/main.py`): gera ou aceita o `X-Request-ID`, guarda num `ContextVar` para os logs e registra uma linha por requisição (status, duração, IP), exceto para arquivos estáticos.
2. `security_headers`: CSP, `X-Frame-Options`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, HSTS em produção e os cabeçalhos `Deprecation`/`Link` nas rotas antigas sem versão.
3. `SelectiveGZipMiddleware` (`app/core/compression.py`): comprime respostas acima de 1 KB, menos as que carregam tokens de sessão ou CSRF.
4. A rota. Exceções viram JSON `{"error": "..."}` nos tratadores globais de `main.py`: `HTTPException`, `DomainError`, validação (422), violações de integridade (409/400) e qualquer erro inesperado (500 com `requestId`, sem detalhes internos em produção).

### Versões da API

As rotas são declaradas sem prefixo e incluídas duas vezes: em `/api/v1` (a atual, documentada em [API.md](API.md) e no Swagger quando `API_DOCS=true`) e em `/api`, mantida por compatibilidade e marcada como obsoleta. Uma versão nova com mudanças incompatíveis entraria como `/api/v2`, sem tirar a v1 do ar de uma vez.

## Dados

O esquema nasce e evolui pelas migrações de `db/migrations/`, aplicadas por `scripts/migrate.py` (`app/migrations.py`). Cada arquivo roda uma vez, dentro de uma transação, com um advisory lock que impede duas execuções ao mesmo tempo, e fica registrado em `schema_migrations` com o checksum.

| Área | Tabelas principais |
| --- | --- |
| Catálogo e conteúdo | `products`, `categories`, `news`, `banners`, `pages`, `policies`, `policy_versions`, `store_settings` |
| Vendas | `orders`, `order_events`, `customers`, `quote_requests`, `reviews` |
| Contas de clientes | `customer_accounts`, `customer_sessions`, `customer_email_verifications` |
| Painel | `admins`, `admin_sessions`, `admin_password_resets`, `audit_logs` |

- O pedido é gravado numa transação que confere preço, estoque e opções no servidor e baixa o estoque com `SELECT ... FOR UPDATE`, para que dois clientes não comprem a última unidade ao mesmo tempo.
- Registros do painel usam exclusão lógica (`deleted_at`) e podem voltar pela lixeira. As alterações feitas no painel, como criar, editar, excluir e enviar imagens, ficam registradas em `audit_logs`.
- As listagens do painel são paginadas e filtradas no banco, com índices criados em `005_admin_list_indexes.sql`.
- As regras comerciais (frete, Pix, limites de valores) estão em `app/services/business_rules.py` e descritas em [REGRAS_DE_NEGOCIO.md](REGRAS_DE_NEGOCIO.md).

## Segurança

- **Sessões**: tokens aleatórios guardados no banco só como hash, em cookie `HttpOnly`, `SameSite` e `Secure` em produção. O painel expira em 12 horas.
- **CSRF**: toda escrita exige o cabeçalho `x-csrf-token`, ligado à sessão.
- **Permissões**: três papéis no painel (`principal`, `conteudo`, `vendas`), conferidos no backend em `app/security.py`.
- **Senhas**: bcrypt. Os códigos de confirmação e de recuperação expiram e têm limite de tentativas.
- **Limite de tentativas**: `app/services/rate_limit.py` conta por IP e por ação (login, cadastro, pedidos, avaliações). Fica na memória do processo.
- **Configuração**: segredos só por variável de ambiente (`app/core/config.py`). Em produção, a aplicação não sobe sem um `SESSION_SECRET` forte.
- **Uploads**: só JPG, PNG, WebP e GIF de até 8 MB, com nome gerado pelo servidor.

## Front-end

- `public/html/`: as páginas, servidas por `app/api/routes/web.py` em `/`, `/novidades`, `/pagina/{slug}` e `/admin`.
- `public/js/store/` e `public/js/admin/`: scripts comuns, um arquivo por assunto, carregados em ordem com `defer`. O `main.js` de cada pasta vem por último e liga os eventos. A formatação segue o `.prettierrc.json`.
- `public/css/`: um arquivo para a loja e um para o painel, com contraste WCAG AA, foco visível e respeito a `prefers-reduced-motion`.
- A CSP não permite scripts embutidos nas páginas da loja e do painel; todo comportamento fica nos arquivos `.js`.

## Testes

- `tests/`: testes de API e de regras com `pytest`, contra um banco PostgreSQL de teste descartável (`TEST_DATABASE_URL`). O esquema é apagado e recriado, então nunca aponte para o banco de produção.
- `tests/e2e/`: testes no Chromium com Playwright (compra completa, painel, teclado) e auditoria de acessibilidade com axe-core.
- `.github/workflows/testes.yml`: roda tudo a cada push e pull request, com um Postgres 16 temporário, e confere que as migrações podem rodar duas vezes sem efeito.

## Implantação

Uma imagem Docker (`Dockerfile`) com um único processo Uvicorn, usuário sem privilégios e código somente leitura; só `/app/uploads` é gravável e deve ser um volume. O passo a passo, com HTTPS, migrações, rollback e backup, está em [DEPLOY.md](DEPLOY.md).

## Limites conhecidos

- O limite de tentativas fica na memória: com vários processos ou containers, cada um conta separado. Para escalar horizontalmente, ele precisaria ir para o banco ou para um Redis.
- As imagens ficam no disco do container. Com mais de uma instância, elas precisariam ir para um armazenamento de objetos (por exemplo, o Storage do Supabase).
