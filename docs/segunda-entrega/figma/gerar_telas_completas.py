from __future__ import annotations

import base64
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image


ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
ASSETS = ROOT / "public" / "assets"
UPLOADS = ROOT / "uploads"

COLORS = {
    "brand": "#01404F",
    "ink": "#17363B",
    "muted": "#75888B",
    "line": "#E4ECEC",
    "paper": "#FBFDFD",
    "mint": "#EAF5F4",
    "mint2": "#DFF0EF",
    "violet": "#F0EAFF",
    "violet2": "#DCCEF8",
    "cyan": "#00B5D3",
    "pink": "#EB2C87",
    "yellow": "#EBC51D",
    "white": "#FFFFFF",
}


def esc(value: str) -> str:
    return escape(value, {"\"": "&quot;"})


def rect(x, y, w, h, fill, rx=0, stroke="none", sw=1):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'


def line(x1, y1, x2, y2, stroke=None, sw=1):
    stroke = stroke or COLORS["line"]
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{sw}"/>'


def circle(cx, cy, r, fill, stroke="none", sw=1):
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'


def text(x, y, value, size=16, color=None, weight=400, anchor="start", family="Arial,sans-serif", letter=0):
    color = color or COLORS["ink"]
    return (f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
            f'font-weight="{weight}" letter-spacing="{letter}" fill="{color}" text-anchor="{anchor}">{esc(value)}</text>')


def data_uri(path: Path, jpeg=False):
    if jpeg:
        with Image.open(path) as source:
            image = source.convert("RGB")
            image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
            buffer = BytesIO()
            image.save(buffer, format="JPEG", quality=88, optimize=True)
            return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


LOGO = data_uri(ASSETS / "criattiva-logo-horizontal.png")
MUG = data_uri(UPLOADS / "aac35499-bf26-4e4a-8046-2600c1df2148.webp", jpeg=True)
FRAME = data_uri(UPLOADS / "1c3f5d34-2807-41e9-a926-c76031d9f210.webp", jpeg=True)


def image(x, y, w, h, href, preserve="xMidYMid slice", clip=None):
    clip_attr = f' clip-path="url(#{clip})"' if clip else ""
    return f'<image x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="{preserve}" href="{href}"{clip_attr}/>'


def button(x, y, w, label, fill=None, color=None, h=52, border="none"):
    fill = fill or COLORS["brand"]
    color = color or COLORS["white"]
    return rect(x, y, w, h, fill, 12, border, 1) + text(x + w / 2, y + h / 2 + 5, label, 15, color, 700, "middle")


def header(cart_count="0"):
    out = [rect(0, 0, 1440, 32, COLORS["brand"]),
           text(720, 21, "Criado com carinho, pensado para você  ✦", 12, COLORS["white"], 600, "middle"),
           rect(0, 32, 1440, 91, COLORS["white"]),
           image(76, 50, 218, 56, LOGO, "xMidYMid meet"),
           text(600, 87, "Produtos", 14, COLORS["ink"], 600),
           text(696, 87, "Novidades", 14, COLORS["muted"], 500),
           text(812, 87, "Sobre", 14, COLORS["muted"], 500),
           text(892, 87, "Contato", 14, COLORS["muted"], 500),
           rect(1112, 53, 112, 47, COLORS["white"], 24, COLORS["line"]),
           text(1168, 82, "Login", 14, COLORS["brand"], 700, "middle"),
           rect(1236, 53, 132, 47, COLORS["white"], 24, COLORS["line"]),
           text(1282, 82, "Sacola", 14, COLORS["ink"], 700, "middle"),
           circle(1342, 76, 14, COLORS["brand"]),
           text(1342, 81, cart_count, 11, COLORS["white"], 700, "middle"),
           line(0, 123, 1440, 123)]
    return "".join(out)


def product_card(x, y, title, price, image_href=None, bg=COLORS["mint"], icon="C", subtitle="PERSONALIZE DO SEU JEITO"):
    w, h, photo_h = 390, 350, 190
    out = [rect(x, y, w, h, COLORS["white"], 18, COLORS["line"]),
           rect(x + 1, y + 1, w - 2, photo_h, bg, 17)]
    if image_href:
        out.append(image(x + 1, y + 1, w - 2, photo_h, image_href))
    else:
        out += [circle(x + w / 2 - 8, y + 92, 54, COLORS["white"]),
                text(x + w / 2 - 8, y + 101, icon, 38, COLORS["brand"], 700, "middle")]
        if icon == "C":
            out.append(rect(x + w / 2 + 28, y + 69, 26, 48, "none", 14, COLORS["brand"], 6))
    out += [rect(x + 16, y + 16, 148, 24, COLORS["white"], 12),
            text(x + 90, y + 32, subtitle, 8, COLORS["brand"], 700, "middle", letter=0.6),
            text(x + 20, y + 228, "CRIATIVA & PERSONALIZADA", 9, COLORS["muted"], 700, letter=1),
            text(x + 20, y + 258, title, 17, COLORS["ink"], 700),
            text(x + 20, y + 300, price, 19, COLORS["brand"], 700),
            rect(x + w - 64, y + 282, 42, 42, COLORS["brand"], 14),
            text(x + w - 43, y + 311, "+", 25, COLORS["white"], 500, "middle")]
    return "".join(out)


def news_card(x, y, title, description, bg, symbol, accent):
    w, h = 390, 280
    return "".join([
        rect(x, y, w, h, COLORS["white"], 18, COLORS["line"]),
        rect(x + 1, y + 1, w - 2, 142, bg, 17),
        circle(x + 194, y + 69, 43, COLORS["white"]),
        text(x + 194, y + 82, symbol, 33, accent, 700, "middle"),
        text(x + 24, y + 177, "DO NOSSO ATELIÊ", 9, accent, 800, letter=1.1),
        text(x + 24, y + 208, title, 16, COLORS["ink"], 700),
        text(x + 24, y + 237, description, 11, COLORS["muted"], 400),
        text(x + 24, y + 261, "Conheça a novidade  →", 10, COLORS["brand"], 700),
    ])


def footer():
    out = [rect(0, 3154, 1440, 276, COLORS["brand"]),
           text(86, 3213, "Criattiva", 27, COLORS["white"], 700),
           text(87, 3236, "GRÁFICA & PERSONALIZADOS", 9, "#B9D1D3", 700, letter=1.2),
           rect(87, 3250, 36, 4, COLORS["cyan"], 2), rect(128, 3250, 36, 4, COLORS["pink"], 2), rect(169, 3250, 36, 4, COLORS["yellow"], 2),
           text(86, 3290, "Criatividade em cada detalhe.", 12, "#DAE8E9"),
           text(86, 3313, "Peças pensadas para transformar ideias em presentes especiais.", 10, "#B9D1D3"),
           text(600, 3213, "Explore", 12, COLORS["white"], 700),
           text(600, 3245, "Início", 11, "#D5E3E4"),
           text(600, 3270, "Produtos", 11, "#D5E3E4"),
           text(600, 3295, "Novidades", 11, "#D5E3E4"),
           text(850, 3213, "Atendimento", 12, COLORS["white"], 700),
           text(850, 3245, "WhatsApp", 11, "#D5E3E4"),
           text(850, 3270, "Instagram", 11, "#D5E3E4"),
           text(850, 3295, "E-mail", 11, "#D5E3E4"),
           text(1100, 3213, "Informações", 12, COLORS["white"], 700),
           text(1100, 3245, "Pagamento e entrega", 11, "#D5E3E4"),
           text(1100, 3270, "Privacidade", 11, "#D5E3E4"),
           text(1100, 3295, "Fale com a gente", 11, "#D5E3E4"),
           line(86, 3360, 1354, 3360, "#356C75"),
           text(86, 3395, "© 2026 Criattiva.sb. Todos os direitos reservados.", 10, "#B9D1D3"),
           text(1354, 3395, "Feito com carinho.", 10, "#B9D1D3", 500, "end")]
    return "".join(out)


def homepage_svg():
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="3430" viewBox="0 0 1440 3430">',
        '<title>Criattiva — página inicial completa</title>',
        '<defs><clipPath id="hero-photo"><rect x="832" y="172" width="520" height="355" rx="28"/></clipPath>'
        '<clipPath id="mug-card"><rect x="92" y="859" width="388" height="190" rx="17"/></clipPath>'
        '<clipPath id="frame-card"><rect x="527" y="859" width="388" height="190" rx="17"/></clipPath>'
        '<clipPath id="gift-card"><rect x="962" y="859" width="388" height="190" rx="17"/></clipPath></defs>',
        rect(0, 0, 1440, 3430, COLORS["white"]), header("0"),
        rect(0, 123, 1440, 500, COLORS["paper"]),
        circle(1290, 196, 98, "#F6F1FF"), circle(1360, 563, 82, "#E9F7F6"),
        text(91, 225, "CRIATIVIDADE EM CADA DETALHE", 10, COLORS["brand"], 800, letter=1.7),
        text(91, 302, "Feito com carinho,", 48, COLORS["ink"], 700, letter=-1.7),
        text(91, 360, "pensado para você.", 48, COLORS["brand"], 700, letter=-1.7),
        text(93, 410, "Peças criativas e personalizadas para deixar", 16, COLORS["muted"]),
        text(93, 435, "cada momento ainda mais especial.", 16, COLORS["muted"]),
        button(91, 475, 225, "Conheça os produtos   →"),
        rect(832, 172, 520, 355, COLORS["mint2"], 28),
        image(832, 172, 520, 355, MUG, "xMidYMid slice", "hero-photo"),
        rect(866, 480, 252, 40, COLORS["white"], 20),
        text(992, 506, "UM PRESENTE COM SIGNIFICADO", 9, COLORS["brand"], 800, "middle", letter=0.8),
        text(1364, 588, "01", 10, COLORS["muted"], 700, "end"),
        line(1305, 584, 1344, 584, COLORS["line"], 3),
        # Product shelf.
        text(91, 700, "PEÇAS COM PERSONALIDADE", 10, COLORS["brand"], 800, letter=1.6),
        text(91, 744, "Feitas para encantar.", 30, COLORS["ink"], 700, letter=-0.7),
        text(91, 775, "Encontre algo especial para você ou para presentear.", 13, COLORS["muted"]),
        text(1348, 744, "Ver todos os produtos  ↗", 11, COLORS["brand"], 700, "end"),
        rect(91, 806, 71, 30, COLORS["brand"], 15), text(126, 826, "Tudo", 10, COLORS["white"], 700, "middle"),
        rect(172, 806, 94, 30, COLORS["white"], 15, COLORS["line"]), text(219, 826, "Canecas", 10, COLORS["muted"], 600, "middle"),
        rect(276, 806, 86, 30, COLORS["white"], 15, COLORS["line"]), text(319, 826, "Quadros", 10, COLORS["muted"], 600, "middle"),
        rect(372, 806, 96, 30, COLORS["white"], 15, COLORS["line"]), text(420, 826, "Presentes", 10, COLORS["muted"], 600, "middle"),
        product_card(91, 858, "Caneca personalizada", "R$ 35,00", MUG),
        product_card(526, 858, "Quadro botânico", "A partir de R$ 48,00", FRAME, "#F6F3ED", subtitle="DECORAÇÃO PERSONALIZADA"),
        product_card(961, 858, "Kit de presente", "R$ 48,00", MUG, "#FCEAF2", subtitle="PRESENTE COM CARINHO"),
        # Custom order banner.
        rect(91, 1260, 1258, 164, COLORS["violet"], 20),
        text(130, 1301, "UM PRESENTE COM SIGNIFICADO", 10, COLORS["brand"], 800, letter=1.6),
        text(130, 1341, "Tem uma ideia em mente?", 25, COLORS["ink"], 700),
        text(130, 1370, "A gente ajuda a transformar em algo especial.", 13, COLORS["muted"]),
        circle(827, 1341, 42, "#E2D7FA"),
        text(827, 1352, "C", 36, COLORS["brand"], 700, "middle"),
        button(1081, 1315, 225, "Pedir um orçamento   →"),
        # News cards.
        text(91, 1500, "DO NOSSO ATELIÊ", 10, COLORS["brand"], 800, letter=1.6),
        text(91, 1544, "Novidades por aqui.", 30, COLORS["ink"], 700, letter=-0.7),
        text(91, 1574, "Novas ideias e coleções para acompanhar de perto.", 13, COLORS["muted"]),
        text(1348, 1544, "Ver todas as novidades  ↗", 11, COLORS["brand"], 700, "end"),
        news_card(91, 1600, "Presentes que aproximam", "Canecas criadas para dividir boas ideias.", "#EAF5F4", "♡", COLORS["brand"]),
        news_card(526, 1600, "Um toque para sua casa", "Arte personalizada com a sua identidade.", "#F5F0E7", "✦", "#B48A32"),
        news_card(961, 1600, "Feito do seu jeito", "Cores, frases e detalhes que contam histórias.", "#FCEAF2", "C", COLORS["pink"]),
        # About.
        rect(0, 1955, 1440, 355, COLORS["paper"]),
        rect(92, 2005, 430, 255, COLORS["brand"], 24),
        circle(306, 2129, 88, "#075564"),
        text(306, 2154, "C", 72, COLORS["white"], 700, "middle"),
        circle(366, 2157, 18, COLORS["yellow"]),
        text(366, 2164, "✦", 17, COLORS["white"], 700, "middle"),
        text(592, 2030, "SOBRE A NOSSA MARCA", 10, COLORS["brand"], 800, letter=1.6),
        text(592, 2080, "Pequenos detalhes.", 31, COLORS["ink"], 700, letter=-0.7),
        text(592, 2118, "Grandes memórias.", 31, COLORS["brand"], 700, letter=-0.7),
        text(592, 2160, "A Criattiva acredita que os detalhes fazem toda a diferença.", 13, COLORS["muted"]),
        text(592, 2186, "Criamos peças com cuidado e personalidade para celebrar", 13, COLORS["muted"]),
        text(592, 2212, "os momentos que importam.", 13, COLORS["muted"]),
        rect(592, 2240, 40, 4, COLORS["cyan"], 2), rect(639, 2240, 40, 4, COLORS["pink"], 2), rect(686, 2240, 40, 4, COLORS["yellow"], 2),
        # Contact cards.
        text(91, 2390, "VAMOS CONVERSAR?", 10, COLORS["brand"], 800, letter=1.6),
        text(91, 2434, "Fale com a Criattiva.", 30, COLORS["ink"], 700, letter=-0.7),
        text(91, 2464, "Escolha o canal que for melhor para você.", 13, COLORS["muted"]),
        rect(91, 2500, 390, 110, COLORS["white"], 16, COLORS["line"]),
        circle(140, 2555, 25, "#E5F5EB"), text(140, 2562, "wa", 14, "#1F8A57", 700, "middle"),
        text(184, 2548, "WhatsApp", 15, COLORS["ink"], 700), text(184, 2573, "Fale diretamente com a nossa equipe", 10, COLORS["muted"]),
        text(445, 2560, "↗", 18, COLORS["brand"], 700, "middle"),
        rect(526, 2500, 390, 110, COLORS["white"], 16, COLORS["line"]),
        circle(575, 2555, 25, "#FBE9F2"), text(575, 2563, "◎", 23, COLORS["pink"], 700, "middle"),
        text(619, 2548, "Instagram", 15, COLORS["ink"], 700), text(619, 2573, "Novidades e bastidores da Criattiva", 10, COLORS["muted"]),
        text(890, 2560, "↗", 18, COLORS["brand"], 700, "middle"),
        rect(961, 2500, 388, 110, COLORS["white"], 16, COLORS["line"]),
        circle(1010, 2555, 25, "#EAF5F4"), text(1010, 2563, "✉", 21, COLORS["brand"], 700, "middle"),
        text(1054, 2548, "E-mail", 15, COLORS["ink"], 700), text(1054, 2573, "Envie sua mensagem para a equipe", 10, COLORS["muted"]),
        text(1324, 2560, "↗", 18, COLORS["brand"], 700, "middle"),
        # Budget request.
        rect(0, 2655, 1440, 499, "#F8F6FC"),
        text(91, 2722, "VAMOS CRIAR ALGO ESPECIAL?", 10, COLORS["brand"], 800, letter=1.6),
        text(91, 2770, "Conte sua ideia", 34, COLORS["ink"], 700, letter=-0.8),
        text(91, 2811, "para a gente.", 34, COLORS["brand"], 700, letter=-0.8),
        text(91, 2855, "Envie sua solicitação de orçamento e nossa equipe", 13, COLORS["muted"]),
        text(91, 2879, "conversa com você para encontrar a melhor solução.", 13, COLORS["muted"]),
        rect(91, 2920, 260, 54, COLORS["brand"], 12), text(221, 2954, "Criar meu orçamento  →", 13, COLORS["white"], 700, "middle"),
        rect(720, 2702, 628, 370, COLORS["white"], 20, COLORS["line"]),
        text(760, 2746, "Peça um orçamento", 18, COLORS["ink"], 700),
        rect(760, 2770, 252, 50, COLORS["white"], 8, COLORS["line"]), text(778, 2801, "Seu nome", 11, "#9AA8AA"),
        rect(1030, 2770, 278, 50, COLORS["white"], 8, COLORS["line"]), text(1048, 2801, "Seu e-mail", 11, "#9AA8AA"),
        rect(760, 2834, 548, 50, COLORS["white"], 8, COLORS["line"]), text(778, 2865, "Telefone / WhatsApp", 11, "#9AA8AA"),
        rect(760, 2898, 548, 83, COLORS["white"], 8, COLORS["line"]), text(778, 2929, "O que você está imaginando?", 11, "#9AA8AA"),
        button(760, 2995, 548, "Solicitar orçamento   →", h=48),
        footer(),
        '</svg>'
    ]
    return "".join(map(str, out))


def product_svg():
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="1280" viewBox="0 0 1440 1280">',
        '<title>Criattiva — detalhe do produto</title>',
        '<defs><clipPath id="product-photo"><rect x="90" y="210" width="640" height="582" rx="24"/></clipPath>'
        '<clipPath id="mini-photo"><rect x="92" y="814" width="114" height="88" rx="12"/></clipPath></defs>',
        rect(0, 0, 1440, 1280, COLORS["white"]), header("1"),
        text(90, 174, "Início  /  Produtos  /  Canecas  /", 11, COLORS["muted"]),
        text(374, 174, "Caneca personalizada", 11, COLORS["brand"], 700),
        rect(90, 210, 640, 582, "#F7F4F1", 24),
        image(90, 210, 640, 582, MUG, "xMidYMid slice", "product-photo"),
        rect(90, 812, 118, 92, "#F7F4F1", 12, COLORS["brand"], 2),
        image(92, 814, 114, 88, MUG, "xMidYMid slice", "mini-photo"),
        rect(224, 812, 118, 92, "#EAF5F4", 12, COLORS["line"]),
        circle(283, 857, 23, COLORS["white"]), text(283, 864, "C", 18, COLORS["brand"], 700, "middle"),
        rect(358, 812, 118, 92, "#FCEAF2", 12, COLORS["line"]),
        circle(417, 857, 23, COLORS["white"]), text(417, 864, "✦", 18, COLORS["pink"], 700, "middle"),
        text(782, 247, "PERSONALIZADOS  •  CANECA", 10, COLORS["brand"], 800, letter=1.4),
        text(782, 304, "Caneca", 39, COLORS["ink"], 700, letter=-1.1),
        text(782, 350, "personalizada", 39, COLORS["ink"], 700, letter=-1.1),
        text(782, 394, "Uma peça feita para acompanhar suas pausas e", 14, COLORS["muted"]),
        text(782, 419, "transformar uma frase especial em presente.", 14, COLORS["muted"]),
        text(782, 474, "R$ 35,00", 30, COLORS["brand"], 700),
        text(782, 505, "Pagamento via Pix, cartão ou dinheiro.", 11, COLORS["muted"]),
        line(782, 532, 1348, 532),
        text(782, 570, "Sua personalização", 14, COLORS["ink"], 700),
        text(782, 595, "Escreva um nome, frase ou detalhe para a arte.", 11, COLORS["muted"]),
        rect(782, 611, 566, 70, COLORS["white"], 9, COLORS["line"]),
        text(800, 642, "Ex.: Café & boas ideias", 12, "#99A6A8"),
        text(782, 724, "Quantidade", 12, COLORS["ink"], 700),
        rect(782, 742, 132, 45, COLORS["white"], 9, COLORS["line"]),
        text(805, 771, "−", 17, COLORS["brand"], 500, "middle"),
        text(848, 771, "1", 13, COLORS["ink"], 700, "middle"),
        text(891, 771, "+", 17, COLORS["brand"], 500, "middle"),
        button(782, 809, 566, "Comprar agora   →", h=58),
        rect(782, 881, 566, 54, COLORS["white"], 12, COLORS["brand"]),
        text(1065, 914, "Adicionar à sacola", 14, COLORS["brand"], 700, "middle"),
        rect(782, 957, 566, 96, COLORS["paper"], 13, COLORS["line"]),
        circle(817, 991, 13, COLORS["mint"]), text(817, 996, "✓", 12, COLORS["brand"], 700, "middle"),
        text(843, 989, "Feito para você", 12, COLORS["ink"], 700),
        text(843, 1011, "Nossa equipe confirma os detalhes da personalização.", 10, COLORS["muted"]),
        circle(817, 1030, 13, COLORS["mint"]), text(817, 1035, "↗", 12, COLORS["brand"], 700, "middle"),
        text(843, 1034, "Calcule a entrega pelo CEP na próxima etapa.", 10, COLORS["muted"]),
        rect(90, 962, 640, 91, COLORS["violet"], 16),
        text(119, 996, "FEITO COM CARINHO", 9, COLORS["brand"], 800, letter=1.2),
        text(119, 1025, "Uma ideia simples pode virar um presente inesquecível.", 12, COLORS["ink"], 600),
        rect(0, 1100, 1440, 180, COLORS["brand"]),
        text(90, 1150, "Precisa de uma arte personalizada?", 22, COLORS["white"], 700),
        text(90, 1181, "Conte sua ideia para a equipe Criattiva.", 12, "#D4E3E4"),
        button(1070, 1140, 278, "Pedir um orçamento   →", fill=COLORS["white"], color=COLORS["brand"], h=52),
        text(90, 1244, "CRIATTIVA.SB  ·  GRÁFICA & PERSONALIZADOS", 9, "#B9D1D3", 700, letter=1.2),
        '</svg>'
    ]
    return "".join(map(str, out))


def homepage_section(svg: str, title: str, y: int, height: int) -> str:
    """Return a viewport crop of the long homepage as its own Figma frame."""
    header, body = svg.split("</defs>", 1)
    header = header.replace(
        'width="1440" height="3430" viewBox="0 0 1440 3430"',
        f'width="1440" height="{height}" viewBox="0 0 1440 {height}"',
    )
    header = header.replace(
        "<title>Criattiva — página inicial completa</title>",
        f"<title>{title}</title>",
    )
    content = body.rsplit("</svg>", 1)[0]
    return f'{header}</defs><g transform="translate(0 {-y})">{content}</g></svg>'


home = homepage_svg()
(OUT / "01_home_completa.svg").write_text(home, encoding="utf-8")
(OUT / "04_produto_detalhe.svg").write_text(product_svg(), encoding="utf-8")
sections = [
    ("01_inicio_produtos.svg", "Início e produtos", 0, 1450),
    ("02_novidades_sobre.svg", "Novidades e sobre", 1450, 860),
    ("03_contato_orcamento.svg", "Contato, orçamento e rodapé", 2310, 1120),
]
for filename, title, y, height in sections:
    (OUT / filename).write_text(homepage_section(home, title, y, height), encoding="utf-8")
print("Telas geradas:")
print(OUT / "01_home_completa.svg")
for filename, *_ in sections:
    print(OUT / filename)
print(OUT / "04_produto_detalhe.svg")
