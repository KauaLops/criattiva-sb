# Referência da API

Arquivo gerado por `python scripts/export_api_docs.py` a partir das rotas do código. Não edite à mão.

Todas as rotas abaixo ficam em `/api/v1`. O prefixo antigo `/api` (sem versão) continua aceito por compatibilidade
e responde com o cabeçalho `Deprecation: true`. Erros voltam como `{"error": "mensagem"}`.

Acesso: **Painel** exige a sessão do painel; **Cliente** exige a conta do cliente conectada; **+ CSRF** exige também o
cabeçalho `x-csrf-token` recebido no login. No painel, cada seção ainda depende da permissão do perfil (principal, conteúdo ou vendas).

Com a documentação ligada (`API_DOCS`), a versão interativa fica em `/api/v1/docs`.

## Loja: conta do cliente

| Método | Rota | Acesso | Descrição |
| --- | --- | --- | --- |
| GET | `/api/v1/store/auth/config` | Pública | Configuração do login de clientes (Google ligado ou não) |
| POST | `/api/v1/store/auth/google` | Pública | Entrar com Google |
| POST | `/api/v1/store/auth/login` | Pública | Entrar com e-mail e senha |
| POST | `/api/v1/store/auth/logout` | Cliente + CSRF | Sair da conta |
| GET | `/api/v1/store/auth/me` | Cliente | Dados da conta conectada |
| GET | `/api/v1/store/auth/orders` | Cliente | Últimos pedidos do cliente conectado |
| POST | `/api/v1/store/auth/password/recovery` | Pública | Pedir código para redefinir a senha |
| POST | `/api/v1/store/auth/password/reset` | Pública | Redefinir a senha com o código |
| POST | `/api/v1/store/auth/register` | Pública | Criar conta de cliente e enviar código por e-mail |
| POST | `/api/v1/store/auth/verify` | Pública | Confirmar e-mail com o código e entrar |

## Loja: público

| Método | Rota | Acesso | Descrição |
| --- | --- | --- | --- |
| GET | `/api/v1/public/about` | Pública | Página Sobre Nós: conteúdo, indicadores reais e avaliações aprovadas |
| GET | `/api/v1/public/home` | Pública | Dados da página inicial da loja |
| GET | `/api/v1/public/news` | Pública | Novidades publicadas |
| POST | `/api/v1/public/orders` | Cliente + CSRF | Finalizar pedido |
| POST | `/api/v1/public/orders/{order_id}/card-payment` | Cliente + CSRF | Pagar o pedido com cartão (Mercado Pago) |
| GET | `/api/v1/public/pages/{slug}` | Pública | Página institucional publicada |
| GET | `/api/v1/public/policies` | Pública | Termos e políticas |
| GET | `/api/v1/public/products/{slug}` | Pública | Página do produto, com as avaliações de quem comprou |
| POST | `/api/v1/public/quotes` | Pública | Pedir orçamento |
| POST | `/api/v1/public/reviews` | Cliente + CSRF | Enviar avaliação (fica em moderação) |
| POST | `/api/v1/public/reviews/photos` | Cliente + CSRF | Enviar foto para a avaliação de um produto |
| POST | `/api/v1/public/reviews/{review_id}/helpful` | Pública | Marcar uma avaliação de produto como útil |
| POST | `/api/v1/public/shipping-quote` | Pública | Calcular frete |

## Pagamentos

| Método | Rota | Acesso | Descrição |
| --- | --- | --- | --- |
| POST | `/api/v1/payments/mercadopago/webhook` | Pública | Notificações de pagamento do Mercado Pago |

## Painel: acesso

| Método | Rota | Acesso | Descrição |
| --- | --- | --- | --- |
| POST | `/api/v1/admin/login` | Pública | Entrar no painel |
| POST | `/api/v1/admin/logout` | Painel + CSRF | Sair do painel |
| GET | `/api/v1/admin/me` | Painel | Dados do administrador conectado |
| POST | `/api/v1/admin/password/change` | Painel + CSRF | Trocar a própria senha |
| POST | `/api/v1/admin/password/recovery` | Pública | Pedir link de redefinição de senha da equipe |
| POST | `/api/v1/admin/password/reset` | Pública | Redefinir senha da equipe com o link recebido |

## Painel: gestão

| Método | Rota | Acesso | Descrição |
| --- | --- | --- | --- |
| GET | `/api/v1/admin/about` | Painel | Ler o conteúdo da página Sobre Nós |
| PUT | `/api/v1/admin/about` | Painel + CSRF | Publicar o conteúdo da página Sobre Nós |
| GET | `/api/v1/admin/admins` | Painel | Listar equipe administrativa |
| POST | `/api/v1/admin/admins` | Painel + CSRF | Criar acesso administrativo |
| PATCH | `/api/v1/admin/admins/{admin_id}` | Painel + CSRF | Alterar acesso administrativo |
| POST | `/api/v1/admin/admins/{admin_id}/sessions/revoke` | Painel + CSRF | Encerrar sessões de um administrador |
| GET | `/api/v1/admin/audit` | Painel | Registro de auditoria |
| GET | `/api/v1/admin/customers/{customer_id}/orders` | Painel | Pedidos de um cliente |
| GET | `/api/v1/admin/dashboard` | Painel | Indicadores do dashboard |
| GET | `/api/v1/admin/orders/{order_id}/details` | Painel | Detalhes de um pedido |
| GET | `/api/v1/admin/policies/{policy_id}/versions` | Painel | Versões anteriores de uma política |
| GET | `/api/v1/admin/settings` | Painel | Ler configurações da loja |
| PUT | `/api/v1/admin/settings/{key}` | Painel + CSRF | Salvar uma configuração da loja |

## Painel: registros

| Método | Rota | Acesso | Descrição |
| --- | --- | --- | --- |
| POST | `/api/v1/admin/media` | Painel + CSRF | Enviar imagem |
| GET | `/api/v1/admin/orders/{order_id}/history` | Painel | Histórico de andamento de um pedido |
| GET | `/api/v1/admin/{resource}` | Painel | Listar registros de uma seção (com paginação opcional) |
| POST | `/api/v1/admin/{resource}` | Painel + CSRF | Criar registro |
| GET | `/api/v1/admin/{resource}/trash` | Painel | Itens na lixeira de uma seção |
| PUT | `/api/v1/admin/{resource}/{record_id}` | Painel + CSRF | Atualizar registro |
| DELETE | `/api/v1/admin/{resource}/{record_id}` | Painel + CSRF | Mover registro para a lixeira |
| PATCH | `/api/v1/admin/{resource}/{record_id}/restore` | Painel + CSRF | Restaurar registro da lixeira |

## Saúde

| Método | Rota | Acesso | Descrição |
| --- | --- | --- | --- |
| GET | `/api/v1/health` | Pública | Processo da API está no ar |
| GET | `/api/v1/ready` | Pública | API pronta (banco de dados acessível) |
