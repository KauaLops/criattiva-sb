# Regras de negócio — Criattiva.sb

Este documento registra as regras aplicadas pela API e pelo painel. A validação do servidor é a fonte final; campos enviados pelo navegador não são considerados confiáveis.

## Catálogo

- O preço do produto precisa ser válido e não pode ser negativo.
- O preço anterior só pode ser informado quando for maior que o preço atual.
- O produto pode ter até 12 imagens e 10 opções de personalização.
- Nomes de personalização não podem se repetir. Opções do tipo lista precisam ter valores não vazios e sem duplicatas.
- Slugs de novidades precisam ser únicos entre as novidades ativas; um slug pode ser usado novamente depois que a novidade anterior for movida para a lixeira. Restaurar uma novidade cujo slug já foi reutilizado exige alterar um dos slugs.
- Produtos sob encomenda não consomem estoque. Os demais só podem ser vendidos dentro do estoque disponível.
- Produtos inativos ou na lixeira não podem ser comprados.

## Pedidos e pagamentos

- O cliente informa nome, e-mail, telefone, rua e cidade. O e-mail precisa ser válido.
- O pedido aceita até 30 linhas de produto e até 50 unidades por produto.
- A API consulta preço, estoque e personalizações no banco; valores enviados pelo navegador não determinam o total.
- O frete é calculado no servidor por pedido: busca na loja custa R$ 0, entrega na mesma cidade custa R$ 2,00 e outras cidades custam R$ 8,00 até 40 km estimados, mais R$ 0,50 por km excedente. O CEP de origem é configurado nas modalidades de entrega.
- O subtotal dos produtos e o frete compõem o total do pedido e o valor incluído no Pix. A localização por CEP é aproximada; se não houver coordenadas, a entrega precisa ser combinada manualmente.
- Estoque e pedido são gravados na mesma transação. Se alguma validação falhar, a operação inteira é revertida.
- O checkout oferece Pix, cartão e dinheiro por padrão. A forma de pagamento e a entrega precisam estar entre as opções ativas configuradas no painel e são mantidas em listas separadas.
- O método escolhido pelo cliente é gravado no pedido. O pagamento é confirmado manualmente pela equipe; o sistema não processa cobranças.
- Clientes cadastrados pelo painel também precisam ter nome e e-mail válidos; o e-mail é normalizado para minúsculas e deve ser único entre clientes ativos.
- O andamento segue esta sequência: recebido → em produção → enviado → concluído. O cancelamento é permitido enquanto o pedido não foi enviado. Pedidos concluídos ou cancelados não podem ser reabertos.
- O estoque reservado é devolvido uma única vez quando um pedido elegível é cancelado. Produtos sob encomenda não alteram o estoque.
- Pagamento segue pendente → pago → reembolsado. O reembolso é registrado manualmente pela equipe; a aplicação não cobra cartões nem processa estornos.

## Conteúdo da loja

- Novidades em rascunho não aparecem publicamente. Publicações agendadas ficam visíveis a partir da data programada.
- Banners precisam estar ativos e dentro do período configurado para aparecer.
- Avaliações de clientes ficam ocultas até serem aprovadas; somente avaliações aprovadas e destacadas aparecem na página inicial.
- As opções de pagamento e entrega precisam ter pelo menos um nome válido e não podem conter duplicatas.
- Links do menu aceitam caminhos internos, âncoras, HTTP/HTTPS, e-mail e telefone. Esquemas executáveis, como `javascript:`, são rejeitados.
- Textos das políticas mantêm uma versão anterior sempre que são editados.

## Acessos e operação

- Há apenas um administrador principal. O primeiro é criado pelo comando de configuração inicial.
- O perfil de conteúdo administra novidades, banners, páginas e políticas. O perfil de vendas administra catálogo, pedidos, clientes, orçamentos e avaliações. O principal pode acessar todas as áreas.
- Alterações administrativas exigem sessão válida e token CSRF e são registradas no histórico.
- Exclusões administrativas são lógicas quando o registro permite restauração. Pedidos e políticas não são apagados pela lixeira.
- Imagens enviadas pelo painel devem ser JPG, PNG, WebP ou GIF e ter até 8 MB.
