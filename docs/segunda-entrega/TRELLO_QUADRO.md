# Quadro Trello — Criattiva.sb

Backlog organizado pelos requisitos e casos de uso do projeto. As listas “Implementado no código — validar” representam funcionalidades observadas na documentação/código e ainda precisam de aceite manual. “Ideias futuras” são propostas para decisão do cliente/grupo.

## Em andamento

### Login de cliente com Google

**Prioridade:** Alta · **RF/RNF:** RF-06; RNF-06 · **Caso de uso:** UC-04

Validar Client ID Web, origens autorizadas, nome e foto de perfil quando disponíveis.

**Aceite:** Login funciona no domínio local e no domínio de produção.

### Homologar autenticação e e-mail

**Prioridade:** Alta · **RF/RNF:** RF-04 a RF-07; RNF-06 · **Caso de uso:** UC-03 a UC-05

Validar SMTP, cadastro, confirmação, recuperação e OAuth no ambiente de desenvolvimento.

**Aceite:** Registrar evidência de sucesso e erros tratados para cada fluxo.

### Importar protótipo no Figma

**Prioridade:** Média · **RF/RNF:** Protótipo · **Caso de uso:** UC-01; UC-04; UC-07

Levar as telas de vitrine, login e checkout para o Figma e ligar os fluxos.

**Aceite:** Protótipo possui três telas e navegação demonstrável.

## A fazer

### Completar relatório das 30 reuniões

**Prioridade:** Alta · **RF/RNF:** Relatório · **Caso de uso:** —

Registrar as 22 reuniões ainda sem assunto/data completa e validar os participantes.

**Aceite:** Todas as 30 datas e assuntos são confirmados pelo grupo.

### Publicar repositório GitHub seguro

**Prioridade:** Alta · **RF/RNF:** Entrega Git · **Caso de uso:** —

Criar repositório do projeto e publicar código sem credenciais, QR Pix, uploads privados ou backups.

**Aceite:** Repositório público acessível e .env/arquivos privados ausentes.

### Registrar contribuições verdadeiras da equipe

**Prioridade:** Alta · **RF/RNF:** Entrega Git · **Caso de uso:** —

Associar os commits futuros a KauaLopes e rafiss5; acrescentar evidências recuperáveis do trabalho anterior.

**Aceite:** Nenhuma tarefa passada é atribuída sem evidência.

### Confirmar banco e hospedagem

**Prioridade:** Alta · **RF/RNF:** RNF-05; RNF-06 · **Caso de uso:** UC-07; UC-09

Validar a conexão com PostgreSQL/Supabase persistente, variáveis e migrações no ambiente alvo.

**Aceite:** Aplicação inicia e conclui fluxo de leitura/escrita no banco hospedado.

## Implementado no código — validar

### Vitrine com catálogo, categorias e novidades

**Prioridade:** Alta · **RF/RNF:** RF-01; RF-15 · **Caso de uso:** UC-01

A loja apresenta produtos ativos, categorias, novidades e destaques configurados.

**Aceite:** Confirmar que produtos inativos e novidades não publicadas não aparecem.

### Imagens e carrossel de produtos

**Prioridade:** Média · **RF/RNF:** RF-01; RF-02 · **Caso de uso:** UC-01; UC-02

Apresentar as imagens cadastradas para cada produto na vitrine/detalhe.

**Aceite:** Imagens carregam com texto alternativo e sem quebrar a tela móvel.

### Personalização e sacola

**Prioridade:** Alta · **RF/RNF:** RF-02; RF-03 · **Caso de uso:** UC-02

Selecionar opções do produto, adicionar à sacola e revisar quantidades/valores.

**Aceite:** Opções selecionadas aparecem no resumo antes do checkout.

### Cadastro com confirmação por e-mail

**Prioridade:** Alta · **RF/RNF:** RF-04; RF-05 · **Caso de uso:** UC-03

Criar conta de cliente e confirmar código enviado por SMTP.

**Aceite:** Conta só libera compra após código válido; código inválido é recusado.

### Login por e-mail e recuperação de senha

**Prioridade:** Alta · **RF/RNF:** RF-06; RF-07 · **Caso de uso:** UC-05

Entrar com senha e testar recuperação por código recebido no e-mail.

**Aceite:** Código expirado/inválido é recusado; nova senha permite login.

### Área do cliente e pedidos

**Prioridade:** Média · **RF/RNF:** RF-08 · **Caso de uso:** UC-06

Exibir dados da conta e pedidos pertencentes ao cliente autenticado.

**Aceite:** Conta A não consegue visualizar pedidos de conta B.

### Checkout protegido e validação do pedido

**Prioridade:** Alta · **RF/RNF:** RF-09; RF-11 · **Caso de uso:** UC-07

Exigir login e validar preço, estoque e personalização no servidor.

**Aceite:** API rejeita pedido anônimo, preço alterado e estoque insuficiente.

### Cotação de entrega

**Prioridade:** Alta · **RF/RNF:** RF-10 · **Caso de uso:** UC-07

Calcular frete conforme retirada, CEP e regras cadastradas pela loja.

**Aceite:** Subtotal, entrega e total são apresentados antes de confirmar.

### Pagamento via Pix

**Prioridade:** Alta · **RF/RNF:** RF-12 · **Caso de uso:** UC-07

Gerar QR Code e copia e cola com o valor total; registrar confirmação manual da equipe.

**Aceite:** Valor inclui frete; status só muda para pago após confirmação da loja.

### Orçamento e contatos da loja

**Prioridade:** Média · **RF/RNF:** RF-13; RF-14 · **Caso de uso:** UC-08

Receber pedido de orçamento e apresentar WhatsApp, Instagram e e-mail cadastrados.

**Aceite:** Formulário valida os campos e links abrem os canais corretos.

### Painel do catálogo e conteúdo

**Prioridade:** Alta · **RF/RNF:** RF-16 · **Caso de uso:** UC-09

Permitir manutenção de produtos, categorias, novidades, banners e páginas.

**Aceite:** Alterações feitas no painel refletem nos endpoints públicos.

### Painel de pedidos e clientes

**Prioridade:** Alta · **RF/RNF:** RF-17 · **Caso de uso:** UC-10

Consultar pedidos/clientes e atualizar o andamento conforme permissões.

**Aceite:** Mudanças ficam registradas no histórico do pedido.

### Perfis e auditoria administrativa

**Prioridade:** Alta · **RF/RNF:** RF-18; RF-19 · **Caso de uso:** UC-09; UC-10

Aplicar perfis principal, conteúdo e vendas e registrar alterações administrativas.

**Aceite:** A API nega ações fora da permissão do perfil.

### Moderação de avaliações

**Prioridade:** Baixa · **RF/RNF:** RF-20 · **Caso de uso:** UC-11

Aprovar ou rejeitar avaliações no painel antes de eventual publicação.

**Aceite:** Avaliação pendente não é exibida publicamente.

### Envio de imagens pelo painel

**Prioridade:** Média · **RF/RNF:** RF-21 · **Caso de uso:** UC-09

Aceitar formatos e tamanhos permitidos e recusar arquivos incompatíveis.

**Aceite:** JPG/PNG/WebP/GIF até 8 MB são aceitos; arquivo inválido é recusado.

## Ideias futuras

### Favoritos de produtos

**Prioridade:** Média · **RF/RNF:** Novo requisito · **Caso de uso:** Novo caso de uso

Permitir que clientes autenticados salvem produtos para rever depois.

**Aceite:** Favoritos ficam associados à conta e podem ser removidos.

### Notificações de pedido por e-mail

**Prioridade:** Média · **RF/RNF:** Novo requisito · **Caso de uso:** Novo caso de uso

Enviar confirmação de recebimento e avisos de mudança de status ao cliente.

**Aceite:** Cliente recebe mensagens somente para eventos previstos e e-mail verificado.

### Confirmação automática do Pix

**Prioridade:** Média · **RF/RNF:** Novo requisito · **Caso de uso:** Novo caso de uso

Avaliar integração de pagamento para receber confirmação automática via provedor/webhook.

**Aceite:** Estado pago só é atualizado após confirmação autenticada do provedor.

### Endereços salvos na conta

**Prioridade:** Baixa · **RF/RNF:** Novo requisito · **Caso de uso:** Novo caso de uso

Permitir salvar e selecionar endereços de entrega em compras futuras.

**Aceite:** Cliente pode cadastrar, editar e selecionar o próprio endereço.

### Painel com indicadores da loja

**Prioridade:** Baixa · **RF/RNF:** Novo requisito · **Caso de uso:** Novo caso de uso

Exibir total de pedidos, vendas e produtos mais solicitados em um período.

**Aceite:** Indicadores usam pedidos válidos e período selecionado.

### Busca e filtros de produtos

**Prioridade:** Média · **RF/RNF:** Novo requisito · **Caso de uso:** Novo caso de uso

Adicionar busca por nome e filtros por categoria/preço na vitrine.

**Aceite:** Busca combina texto e filtros e informa quando não há resultados.

### Melhorias de acessibilidade

**Prioridade:** Média · **RF/RNF:** RNF-08 · **Caso de uso:** Todos

Revisar contraste, teclado, foco visível, rótulos e leitura por tecnologia assistiva.

**Aceite:** Fluxos essenciais podem ser operados sem mouse e sem perda de contexto.
