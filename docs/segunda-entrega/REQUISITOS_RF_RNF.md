# Requisitos RF/RNF — Criattiva.sb

Versão 1.0 · 27/11/2026

## Base e legenda

Levantamento baseado no README, regras de negócio, rotas/API, interface e migrações. Evidência não substitui teste de aceite. Implementado requer validação manual; parcial depende de configuração/revisão; pendente precisa de decisão ou medição.

## Requisitos funcionais

### RF-01 — Consultar catálogo

Exibir produtos ativos, categorias, novidades e itens destacados.

**Estado:** Implementado no código; aceite manual pendente.  
**Evidência:** public/store.js; /api/public/home

### RF-02 — Personalizar produto

Exibir detalhes e opções de personalização disponíveis.

**Estado:** Implementado no código; aceite manual pendente.  
**Evidência:** public/store.js; products.custom_options

### RF-03 — Gerenciar sacola

Adicionar produtos e revisar itens e valores antes da compra.

**Estado:** Implementado; persistência entre sessões não confirmada.  
**Evidência:** public/store.js

### RF-04 — Criar conta

Cadastrar cliente usando nome, e-mail e senha.

**Estado:** Implementado; depende de SMTP.  
**Evidência:** /api/store/auth/register

### RF-05 — Confirmar e-mail

Exigir confirmação de código enviado por e-mail antes de liberar a compra.

**Estado:** Implementado; envio depende de SMTP configurado.  
**Evidência:** /api/store/auth/verify; README

### RF-06 — Entrar por senha ou Google

Validar credenciais de cliente ou token Google com Client ID configurado.

**Estado:** Implementado; Google depende de OAuth/origens autorizadas.  
**Evidência:** /api/store/auth/login; /google

### RF-07 — Recuperar senha

Enviar código de recuperação por e-mail e permitir redefinição de senha.

**Estado:** Implementado; depende de SMTP.  
**Evidência:** /api/store/auth/password/recovery; /reset

### RF-08 — Consultar conta e pedidos

Permitir que cliente autenticado consulte conta e próprios pedidos.

**Estado:** Endpoints implementados; validar exibição atual.  
**Evidência:** /api/store/auth/me; /orders

### RF-09 — Exigir login para comprar

Exigir sessão de cliente para criar pedido.

**Estado:** Implementado na API e documentado.  
**Evidência:** customer_write_auth; README

### RF-10 — Calcular entrega

Cotação conforme modalidade, CEP e regras de frete cadastradas.

**Estado:** Implementado; distância pode ser aproximada.  
**Evidência:** /api/public/shipping-quote; app/services/shipping.py

### RF-11 — Registrar pedido com integridade

Recalcular preços e validar estoque/opções no servidor; gravar pedido/estoque em transação.

**Estado:** Implementado e documentado.  
**Evidência:** /api/public/orders; regras de negócio

### RF-12 — Oferecer pagamentos

Mostrar modalidades ativas; gerar Pix QR/copia e cola com valor total.

**Estado:** Pix implementado; confirmação manual. A aplicação não processa cartão.  
**Evidência:** app/services/pix.py; README

### RF-13 — Solicitar orçamento

Receber nome, e-mail, telefone e detalhes do pedido de orçamento.

**Estado:** Implementado no código.  
**Evidência:** /api/public/quotes; public/store.js

### RF-14 — Acessar contato

Apresentar canais comerciais configurados, como WhatsApp, Instagram e e-mail.

**Estado:** Implementado conforme dados do painel.  
**Evidência:** company settings; public/store.js

### RF-15 — Consultar conteúdo público

Exibir páginas, políticas, novidades e banners publicados/ativos.

**Estado:** Implementado no código/modelo de dados.  
**Evidência:** /api/public/news; /pages; /policies

### RF-16 — Administrar catálogo e conteúdo

Equipe autorizada mantém produtos, categorias, novidades, banners, páginas e configurações.

**Estado:** Implementado conforme módulos do painel.  
**Evidência:** app/api/routes/resources.py; public/admin.js

### RF-17 — Administrar clientes e pedidos

Equipe autorizada consulta clientes/pedidos, atualiza andamento e histórico.

**Estado:** Implementado conforme módulos do painel.  
**Evidência:** app/api/routes/admin.py; resources.py

### RF-18 — Controlar perfis administrativos

Separar perfis principal, conteúdo e vendas e validar permissões no servidor.

**Estado:** Implementado e documentado.  
**Evidência:** app/security.py; admin routes

### RF-19 — Auditar alterações

Registrar atividade administrativa e permitir lixeira/restauração quando aplicável.

**Estado:** Implementado conforme código/documentação.  
**Evidência:** app/services/audit.py; resources.py

### RF-20 — Moderar avaliações

Equipe deve consultar avaliações e controlar aprovação/destaque antes de publicação.

**Estado:** Moderação implementada; validar apresentação pública após mudanças recentes.  
**Evidência:** reviews; regras de negócio

### RF-21 — Enviar imagens

Aceitar JPG, PNG, WebP ou GIF até 8 MB no painel.

**Estado:** Implementado e documentado.  
**Evidência:** resources.py; README

## Requisitos não funcionais

### RNF-01 — Segurança de sessão

Usar cookies HttpOnly, SameSite=Strict, expiração e proteção CSRF nas operações administrativas.

**Estado:** Implementado/documentado; revisar em homologação.  
**Evidência:** README; app/security.py

### RNF-02 — Proteção de credenciais

Armazenar senhas com bcrypt; guardar credenciais/segredos em variáveis de ambiente e manter .env fora do Git.

**Estado:** Implementado/documentado; conferir antes de publicar.  
**Evidência:** README; .gitignore

### RNF-03 — Integridade

Validar preços, estoque e opções no servidor e atualizar pedido/estoque em transação.

**Estado:** Implementado/documentado.  
**Evidência:** business_rules.py; regras de negócio

### RNF-04 — Privacidade e acesso

Restringir dados do cliente à conta própria e a equipe autorizada; definir retenção e descarte.

**Estado:** Controle de acesso existe; prazo de retenção pendente.  
**Evidência:** customer_dependencies.py; perfis admin

### RNF-05 — Operação e recuperação

Usar banco PostgreSQL persistente, rotina de backup e cópia segura de uploads.

**Estado:** Script/documentação existem; frequência e destino de produção pendentes.  
**Evidência:** scripts/backup.py; README

### RNF-06 — Produção

Usar HTTPS, APP_ENV=production, SESSION_SECRET aleatório de 32+ caracteres e OAuth configurado para o domínio.

**Estado:** Documentado; validar na hospedagem.  
**Evidência:** README; .env.example

### RNF-07 — Usabilidade/responsividade

Vitrine, login, sacola e painel funcionam em telas móveis/desktop e dão feedback claro.

**Estado:** CSS responsivo existe; aceite em telas reais pendente.  
**Evidência:** public/store.css; admin.css

### RNF-08 — Acessibilidade

Usar rótulos, foco visível, teclado e mensagens anunciadas por leitores de tela.

**Estado:** Auditoria e aceite WCAG/teclado pendentes.  
**Evidência:** Critério de homologação

### RNF-09 — Compatibilidade

Acordar e validar versões-alvo de Edge, Chrome, Firefox e Safari.

**Estado:** Matriz de navegadores não registrada.  
**Evidência:** Pendente

### RNF-10 — Manutenibilidade

Manter separação entre rotas, serviços, regras, interface e migrações.

**Estado:** Arquitetura modular observada no código.  
**Evidência:** app/api; app/services; db/migrations

### RNF-11 — Desempenho/disponibilidade

Definir metas de resposta e disponibilidade e medi-las no ambiente hospedado.

**Estado:** Metas e medições pendentes.  
**Evidência:** Pendente

## Casos de uso

| ID | Caso de uso | Fluxo | RF |
|---|---|---|---|
| UC-01 | Explorar vitrine | Visitante navega por produtos, categorias e novidades. | RF-01, RF-02, RF-15 |
| UC-02 | Montar sacola | Visitante escolhe opções e revisa itens antes da compra. | RF-02, RF-03 |
| UC-03 | Criar conta e confirmar e-mail | Cliente cadastra conta e valida o código enviado. | RF-04, RF-05 |
| UC-04 | Entrar com Google | Cliente autoriza Google e a aplicação valida o token. | RF-06 |
| UC-05 | Recuperar acesso | Cliente solicita código e redefine a senha. | RF-07 |
| UC-06 | Consultar pedidos | Cliente autenticado consulta seus próprios pedidos. | RF-08 |
| UC-07 | Finalizar compra | Cliente autenticado informa entrega e pagamento; API valida e registra o pedido. | RF-09, RF-10, RF-11, RF-12 |
| UC-08 | Pedir orçamento/contato | Visitante envia orçamento ou acessa canal comercial. | RF-13, RF-14 |
| UC-09 | Administrar loja | Equipe autorizada atualiza catálogo, conteúdo, configurações e imagens. | RF-16, RF-18, RF-21 |
| UC-10 | Operar pedidos | Equipe consulta pedido/cliente e registra andamento. | RF-17, RF-19 |
| UC-11 | Moderar avaliação | Equipe analisa aprovação e destaque de avaliação. | RF-20 |