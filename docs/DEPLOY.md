# Guia de implantação

Este guia leva a Criattiva.sb para produção com Docker. A aplicação é um único processo (API, loja e painel) que precisa de um banco PostgreSQL e de uma pasta persistente para as imagens enviadas pelo painel. O HTTPS fica a cargo da plataforma de hospedagem ou de um proxy reverso na frente do container.

```
Navegador ──HTTPS──> plataforma ou proxy (TLS) ──HTTP──> container criattiva-sb:3000 ──> PostgreSQL (Supabase)
                                                              │
                                                              └── volume /app/uploads
```

## 1. O que você precisa

- Docker instalado na máquina que vai construir a imagem.
- Um banco PostgreSQL 15 ou mais novo. Em produção, o projeto usa o Supabase.
- Um domínio com HTTPS. A maioria das plataformas (Render, Railway, Fly.io etc.) já entrega o certificado; num servidor próprio, use um proxy reverso como o Caddy (seção 5).
- As credenciais de produção **novas**. As que ficaram no `.env` antigo precisam ser trocadas antes de abrir a loja.

## 2. Variáveis de ambiente

Crie um arquivo `.env.producao` fora do repositório (ou cadastre as variáveis no painel da hospedagem). Nunca faça commit dele.

| Variável | Obrigatória | Exemplo / observação |
| --- | --- | --- |
| `DATABASE_URL` | sim | `postgresql://usuario:senha@host:5432/postgres`. No Supabase, use a string de conexão do painel. |
| `PGSSLMODE` | no Supabase | `require`. |
| `SESSION_SECRET` | sim | Segredo aleatório com 32 caracteres ou mais. Gere com `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Sem ele, a aplicação não sobe em produção. |
| `PUBLIC_APP_URL` | sim | `https://sua-loja.com.br`. Usado nos links enviados por e-mail. |
| `FORWARDED_ALLOW_IPS` | atrás de proxy | IP do proxy que repassa as requisições (padrão `127.0.0.1`). Veja a seção 5. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURE`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM` | para e-mails | Necessárias para o cadastro de clientes e a recuperação de senha. |
| `MERCADOPAGO_PUBLIC_KEY`, `MERCADOPAGO_ACCESS_TOKEN` | para cartão online e Pix automático | Credenciais de **produção** do Mercado Pago. Só o Access Token já liga o Pix automático; o cartão online precisa das duas. Sem elas, o cartão é combinado com a loja e o Pix é confirmado manualmente. |
| `MERCADOPAGO_WEBHOOK_SECRET` | com Pix automático ou cartão online | Chave das notificações. Cadastre a URL `https://sua-loja.com.br/api/v1/payments/mercadopago/webhook` no Mercado Pago. |
| `CARD_PAYMENTS_MAINTENANCE` | até o cartão ficar pronto | Padrão `true`: o cartão aparece no checkout como "em manutenção" e a loja não aceita pedidos com ele. Use `false` para liberar o cartão. |
| `REVIEWS_REQUIRE_PURCHASE` | quando a loja for ao ar | `true` faz a avaliação de produto valer só para quem comprou e pagou. Sem ela (padrão `false`), qualquer cliente com conta avalia. |
| `GOOGLE_CLIENT_ID` | opcional | Liga o botão "Entrar com Google". Cadastre o domínio HTTPS nas origens autorizadas do Google Cloud. |
| `API_DOCS` | opcional | `false` (padrão em produção). `true` libera o Swagger em `/api/v1/docs`. |
| `LOG_FORMAT`, `LOG_LEVEL` | opcional | Padrão em produção: `json` e `INFO`. |
| `PORT` | opcional | Porta interna do container (padrão `3000`). Algumas plataformas definem sozinhas. |

A imagem já define `APP_ENV=production`, o que liga cookies `Secure`, o cabeçalho HSTS e as mensagens de erro genéricas.

## 3. Construir a imagem

Marque cada imagem com o commit. Assim, voltar para uma versão anterior é só rodar a imagem antiga.

```bash
docker build -t criattiva-sb:$(git rev-parse --short HEAD) .
```

O `.dockerignore` deixa de fora `.env`, `.git`, `tests/`, `docs/`, `uploads/` e `backups/`. A imagem leva só `app/`, `db/`, `public/`, `scripts/` e as dependências de produção. O processo roda com um usuário sem privilégios e só consegue gravar em `/app/uploads`.

## 4. Primeira implantação

Nos exemplos, `TAG` é a marcação gerada no passo anterior.

```bash
# 1. Cria as tabelas e o conteúdo inicial. Rodar de novo não altera nada.
docker run --rm --env-file .env.producao criattiva-sb:TAG python scripts/migrate.py

# 2. Cria o administrador principal (pede nome, e-mail e senha).
docker run --rm -it --env-file .env.producao criattiva-sb:TAG python scripts/create_admin.py

# 3. Sobe a aplicação com a pasta de imagens num volume persistente.
docker run -d --name criattiva --restart unless-stopped \
  --env-file .env.producao \
  -p 127.0.0.1:3000:3000 \
  -v criattiva-uploads:/app/uploads \
  criattiva-sb:TAG
```

Depois, confira:

- `https://sua-loja.com.br/api/v1/health` responde `{"status": "ok"}`.
- `https://sua-loja.com.br/api/v1/ready` responde `{"status": "ok", "database": "ok"}`.
- `docker ps` mostra o container como `healthy`.
- No painel, configure o Pix em **Configurações → Formas de pagamento** e confira as modalidades de entrega.

Em plataformas que constroem a imagem a partir do repositório, aponte para o `Dockerfile` da raiz, cadastre as variáveis da seção 2, configure um disco persistente em `/app/uploads`, use `/api/v1/ready` como verificação de saúde e rode `python scripts/migrate.py` como comando de pré-implantação ("release command" ou "pre-deploy").

## 5. HTTPS e proxy reverso

O container fala HTTP. O certificado fica no proxy ou na plataforma, que repassa a requisição com os cabeçalhos `X-Forwarded-For` e `X-Forwarded-Proto`. O Uvicorn só aceita esses cabeçalhos quando vêm de um IP listado em `FORWARDED_ALLOW_IPS`. Isso importa porque o limite de tentativas de login e de pedidos conta por IP: sem confiar no proxy, todos os clientes dividem o mesmo limite; confiando em qualquer um, um atacante consegue trocar de IP só mudando o cabeçalho.

- **Plataforma de hospedagem**: consulte a faixa de IPs do proxy da plataforma. Se o container não puder ser acessado diretamente pela internet, só pelo proxy, `FORWARDED_ALLOW_IPS=*` é aceitável.
- **Servidor próprio com Caddy** (o Caddy emite e renova o certificado sozinho). Exemplo de `Caddyfile`:

  ```
  sua-loja.com.br {
      reverse_proxy 127.0.0.1:3000
  }
  ```

  Com o container publicado só em `127.0.0.1:3000` (como no passo 3), o Caddy roda na mesma máquina. Nesse caso, use como `FORWARDED_ALLOW_IPS` o IP do gateway da rede do Docker, que é por onde o Caddy chega ao container; você o encontra com `docker network inspect bridge`.

O HSTS (`Strict-Transport-Security`) é enviado em produção. Só abra a loja depois que o HTTPS estiver funcionando no domínio.

## 6. Atualizar para uma nova versão

1. Faça o backup do banco (seção 8).
2. Construa a imagem da nova versão: `docker build -t criattiva-sb:NOVA .`
3. Aplique as migrações com a imagem nova: `docker run --rm --env-file .env.producao criattiva-sb:NOVA python scripts/migrate.py`
4. Troque o container:

   ```bash
   docker stop criattiva && docker rm criattiva
   docker run -d --name criattiva --restart unless-stopped --env-file .env.producao \
     -p 127.0.0.1:3000:3000 -v criattiva-uploads:/app/uploads criattiva-sb:NOVA
   ```

5. Confira `/api/v1/ready` e faça um pedido de teste.

## 7. Voltar para a versão anterior (rollback)

- **Só o código mudou**: pare o container e suba a imagem anterior (`criattiva-sb:ANTERIOR`) com o mesmo comando do passo 4. O volume de imagens continua o mesmo.
- **Houve migração**: as migrações só andam para frente; não existe "desfazer". Por isso, escreva migrações que a versão anterior aguenta: adicionar tabelas, colunas opcionais e índices é seguro. Remover ou renomear colunas deve ficar para uma versão seguinte, depois que nenhum código usar mais o que vai sair. Se ainda assim uma migração quebrar a versão anterior, restaure o backup feito no passo 1 da atualização (seção 8) e suba a imagem anterior.

## 8. Backup e restauração

O backup usa o `pg_dump` da imagem oficial do PostgreSQL. Use a mesma versão principal do servidor (no Supabase, veja em **Settings → Infrastructure**); no exemplo, 17.

```bash
mkdir -p backups
docker run --rm -v "$PWD/backups:/backups" --env-file .env.producao postgres:17 \
  sh -c 'pg_dump --format=custom --no-owner --file /backups/criattiva-$(date -u +%Y%m%dT%H%M%SZ).dump "$DATABASE_URL"'
```

O `scripts/backup.py` faz o mesmo quando o `pg_dump` está instalado na máquina.

Para restaurar num banco **vazio** (por exemplo, um projeto novo do Supabase), use:

```bash
docker run --rm -v "$PWD/backups:/backups" postgres:17 \
  pg_restore --no-owner --dbname "postgresql://usuario:senha@host:5432/postgres" /backups/ARQUIVO.dump
```

As imagens enviadas pelo painel ficam no volume, não no banco. Copie o volume junto:

```bash
docker run --rm -v criattiva-uploads:/dados -v "$PWD/backups:/backups" alpine \
  tar czf /backups/uploads-$(date -u +%Y%m%d).tar.gz -C /dados .
```

Agende os dois backups (por exemplo, todo dia) e guarde as cópias fora do servidor. Teste uma restauração de vez em quando: um backup que nunca foi restaurado não é garantia.

## 9. Acompanhamento

- `/api/v1/health` diz se o processo está no ar; `/api/v1/ready` diz se ele também alcança o banco.
- Os logs saem em JSON, uma linha por requisição, com `request_id`, rota, status, duração e IP do cliente: `docker logs -f criattiva`. Todo erro 500 devolve um `requestId` que aparece no log, para achar o problema quando um cliente relatar.
- A aplicação roda com um único processo por container. O limite de tentativas fica na memória de cada processo, então, se você subir mais de um container, cada um conta separado.

## 10. Antes de abrir a loja

- [ ] Credenciais antigas trocadas: senha do banco, senha de app do Gmail, token do Mercado Pago e Client ID do Google.
- [ ] `SESSION_SECRET` novo e aleatório.
- [ ] HTTPS funcionando no domínio e `PUBLIC_APP_URL` com `https://`.
- [ ] `FORWARDED_ALLOW_IPS` com o IP do proxy.
- [ ] `python scripts/migrate.py` aplicado e `--status` sem pendências.
- [ ] Administrador principal criado; Pix e entrega configurados no painel.
- [ ] Volume de `uploads` persistente e backups agendados.
- [ ] `API_DOCS=false`.

## Sem Docker

Num servidor com Python 3.12, o processo é o mesmo:

```bash
pip install -r requirements.txt
python scripts/migrate.py
APP_ENV=production python -m uvicorn app.main:app --host 0.0.0.0 --port 3000 --proxy-headers --forwarded-allow-ips="IP_DO_PROXY" --no-access-log
```
