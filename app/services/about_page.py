"""Página "Sobre Nós": conteúdo padrão, validação do que o painel salva e indicadores reais da loja.

O conteúdo fica em store_settings, na chave "about", como as demais configurações da loja. Endereço,
telefone, WhatsApp, Instagram, horário e formas de entrega não são repetidos aqui: a página usa as
informações comerciais e de entrega que já existem nas configurações.
"""
from copy import deepcopy
from datetime import date

from fastapi import HTTPException

from ..repositories.reviews import ReviewRepository
from .business_rules import _is_safe_link, _validate_image_address

SECTION_KEYS = ["hero", "story", "essence", "differentials", "process", "team", "numbers", "gallery", "testimonials", "location", "cta"]
SECTION_NAMES = {
    "hero": "Abertura",
    "story": "Nossa história",
    "essence": "Nossa essência",
    "differentials": "O que nos torna especiais",
    "process": "Como a mágica acontece",
    "team": "Por trás da Criattiva",
    "numbers": "Nossa trajetória em números",
    "gallery": "Nossos bastidores",
    "testimonials": "O que nossos clientes dizem",
    "location": "Onde estamos",
    "cta": "Chamada final",
}
ICONS = {"brush", "sparkle", "chat", "heart", "layers", "shield", "gift", "star", "box", "truck", "leaf", "smile"}
METRIC_KEYS = ["customers", "products", "orders", "years", "rating"]
MANUAL_METRICS = {"customers", "products", "orders"}

DEFAULT_ABOUT = {
    "sectionOrder": list(SECTION_KEYS),
    "sections": {key: {"enabled": True} for key in SECTION_KEYS},
    "seo": {
        "title": "Sobre Nós · Criattiva.sb",
        "description": "Conheça a Criattiva.sb: produtos criativos e personalizados, feitos com carinho para transformar ideias em momentos especiais.",
        "image": "",
    },
    "hero": {
        "kicker": "SOBRE NÓS",
        "title": "Transformamos ideias em momentos especiais.",
        "subtitle": "A Criattiva.sb cria produtos personalizados que guardam nomes, datas, fotos e sentimentos. Cada pedido começa com uma história, e a gente cuida para que ela chegue até você do jeitinho que foi imaginada.",
        "image": "/assets/logo-criattiva-quadrado-petroleo.jpeg",
        "imageAlt": "Logotipo da Criattiva.sb",
        "buttonText": "Conheça nossos produtos",
        "buttonUrl": "/#produtos",
    },
    "story": {
        "kicker": "NOSSA HISTÓRIA",
        "title": "Tudo começa com uma ideia.",
        "intro": "Por trás de cada caneca, caderno ou lembrancinha existe alguém querendo emocionar outra pessoa. É para esses momentos que a Criattiva existe.",
        "blocks": [],
        "timelineTitle": "Nossa linha do tempo",
        "timeline": [],
    },
    "essence": {
        "kicker": "NOSSA ESSÊNCIA",
        "title": "O que guia cada peça que criamos.",
        "mission": "Transformar ideias e sentimentos em produtos personalizados que aproximam pessoas e deixam memórias bonitas.",
        "vision": "Ser a marca lembrada sempre que alguém quiser presentear com afeto, criatividade e um toque único.",
        "values": ["Carinho em cada detalhe", "Criatividade com propósito", "Transparência no atendimento", "Compromisso com o prazo combinado"],
    },
    "differentials": {
        "kicker": "O QUE NOS TORNA ESPECIAIS",
        "title": "Mais do que produtos, a gente entrega cuidado.",
        "items": [
            {"icon": "brush", "title": "Produtos personalizados", "text": "Nome, foto, cores e frases: cada peça é pensada para quem vai receber."},
            {"icon": "sparkle", "title": "Criatividade e exclusividade", "text": "Ideias que fogem do óbvio e combinam com a sua história."},
            {"icon": "chat", "title": "Atendimento humanizado", "text": "Você fala com gente de verdade, que escuta e ajuda a decidir."},
            {"icon": "heart", "title": "Cuidado em cada detalhe", "text": "Da arte à embalagem, nada sai do ateliê sem uma última conferida."},
            {"icon": "layers", "title": "Qualidade dos materiais", "text": "Escolhemos materiais que valorizam a personalização e duram."},
            {"icon": "shield", "title": "Compromisso com o cliente", "text": "Combinou, cumpriu: prazos claros e acompanhamento do pedido."},
        ],
    },
    "process": {
        "kicker": "COMO A MÁGICA ACONTECE",
        "title": "Da sua ideia até as suas mãos.",
        "steps": [
            {"title": "Você compartilha sua ideia", "text": "Conte o que imaginou: nome, tema, cores, uma foto ou só a vontade de surpreender."},
            {"title": "Desenvolvemos a personalização", "text": "Criamos a arte e alinhamos os detalhes com você antes de produzir."},
            {"title": "Preparamos seu produto com carinho", "text": "A produção acontece com atenção ao acabamento de cada peça."},
            {"title": "Embalamos cada detalhe", "text": "Tudo é conferido e embalado para chegar bonito e protegido."},
            {"title": "Seu pedido chega até você", "text": "Entregamos ou deixamos pronto para retirada, como for melhor para você."},
        ],
    },
    "team": {
        "kicker": "POR TRÁS DA CRIATTIVA",
        "title": "Pessoas que colocam o coração no que fazem.",
        "welcome": "",
        "welcomeSignature": "",
        "members": [],
    },
    "numbers": {
        "kicker": "NOSSA TRAJETÓRIA EM NÚMEROS",
        "title": "Cada número é uma história que ajudamos a contar.",
        "foundedYear": None,
        "metrics": {
            "customers": {"enabled": True, "label": "clientes atendidos", "mode": "auto", "value": None},
            "products": {"enabled": True, "label": "produtos personalizados", "mode": "auto", "value": None},
            "orders": {"enabled": True, "label": "pedidos entregues", "mode": "auto", "value": None},
            "years": {"enabled": True, "label": "anos de experiência"},
            "rating": {"enabled": True, "label": "avaliação média dos clientes"},
        },
    },
    "gallery": {
        "kicker": "NOSSOS BASTIDORES",
        "title": "Um pouquinho do nosso dia a dia.",
        "images": [],
    },
    "testimonials": {
        "kicker": "O QUE NOSSOS CLIENTES DIZEM",
        "title": "Quem recebe, sente.",
        "limit": 12,
    },
    "location": {
        "kicker": "ONDE ESTAMOS",
        "title": "Feito em Serra Branca, Paraíba.",
        "text": "Atendemos pelo WhatsApp e pelo Instagram, com entrega ou retirada combinada com você.",
        "showMap": True,
    },
    "cta": {
        "title": "Vamos criar algo especial juntos?",
        "text": "Conte sua ideia para a gente. Do primeiro rascunho à entrega, cuidamos de cada detalhe com você.",
        "primaryText": "Explorar nossos produtos",
        "primaryUrl": "/#produtos",
        "secondaryText": "Falar com a gente",
        "secondaryUrl": "",
    },
}

# Limites de tamanho dos campos de texto (o restante usa TEXT_LIMIT).
TEXT_LIMIT = 300
LONG_TEXT_LIMIT = 2000
LONG_FIELDS = {"subtitle", "intro", "text", "mission", "vision", "welcome", "bio", "description"}
LIST_LIMITS = {"blocks": 8, "timeline": 30, "values": 10, "items": 12, "steps": 8, "members": 12, "images": 40}


def _bad(message: str):
    raise HTTPException(status_code=400, detail=message)


def _text(value, field: str, label: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        _bad(f"Confira o campo {label}.")
    text = str(value).strip()
    limit = 2048 if field in {"image", "link"} else LONG_TEXT_LIMIT if field in LONG_FIELDS else TEXT_LIMIT
    if len(text) > limit:
        _bad(f"O campo {label} pode ter até {limit} caracteres.")
    return text


def _link(value, label: str) -> str:
    text = _text(value, "link", label)
    if text and not _is_safe_link(text):
        _bad(f"O link de {label} precisa começar com /, #, https://, mailto: ou tel:.")
    return text


def _image(value, label: str) -> str:
    text = _text(value, "image", label)
    _validate_image_address(text, label)
    return text


def _list(value, key: str, label: str) -> list:
    if value is None:
        return []
    if not isinstance(value, list):
        _bad(f"Confira a lista de {label}.")
    if len(value) > LIST_LIMITS[key]:
        _bad(f"A lista de {label} pode ter até {LIST_LIMITS[key]} itens.")
    return value


def _dict(value, label: str) -> dict:
    if value is None:
        return {}
    if not isinstance(value, dict):
        _bad(f"Confira a seção {label}.")
    return value


def _flag(value, default: bool = True) -> bool:
    return value if isinstance(value, bool) else default


def _items(value, key: str, label: str, fields: dict) -> list:
    """Normaliza uma lista de objetos. fields: nome -> tipo ("text", "image" ou "link")."""
    result = []
    for raw in _list(value, key, label):
        raw = _dict(raw, label)
        item = {}
        for name, kind in fields.items():
            if kind == "image":
                item[name] = _image(raw.get(name), f"imagem de {label}")
            elif kind == "link":
                item[name] = _link(raw.get(name), label)
            elif kind == "icon":
                icon = _text(raw.get(name), name, "ícone")
                item[name] = icon if icon in ICONS else "sparkle"
            else:
                item[name] = _text(raw.get(name), name, f"{label} ({name})")
        result.append(item)
    return result


def normalize_about(value) -> dict:
    """Valida e limpa o conteúdo enviado pelo painel. Campos ausentes recebem o padrão."""
    value = _dict(value, "Sobre Nós")
    defaults = DEFAULT_ABOUT
    result = deepcopy(defaults)

    order = value.get("sectionOrder")
    if order is not None:
        if not isinstance(order, list) or any(key not in SECTION_KEYS for key in order):
            _bad("Confira a ordem das seções.")
        result["sectionOrder"] = list(dict.fromkeys(order)) + [key for key in SECTION_KEYS if key not in order]
    sections = _dict(value.get("sections"), "seções")
    result["sections"] = {key: {"enabled": _flag(_dict(sections.get(key), key).get("enabled"))} for key in SECTION_KEYS}

    seo = _dict(value.get("seo"), "SEO")
    result["seo"] = {
        "title": _text(seo.get("title", defaults["seo"]["title"]), "title", "título para buscadores"),
        "description": _text(seo.get("description", defaults["seo"]["description"]), "description", "descrição para buscadores"),
        "image": _image(seo.get("image"), "imagem de compartilhamento"),
    }

    def section(key: str) -> dict:
        return _dict(value.get(key), SECTION_NAMES[key])

    def texts(source: dict, key: str, names: list[str]) -> dict:
        return {name: _text(source.get(name, defaults[key].get(name)), name, f"{SECTION_NAMES[key]}: {name}") for name in names}

    hero = section("hero")
    result["hero"] = {
        **texts(hero, "hero", ["kicker", "title", "subtitle", "imageAlt", "buttonText"]),
        "image": _image(hero.get("image", defaults["hero"]["image"]), "imagem da abertura"),
        "buttonUrl": _link(hero.get("buttonUrl", defaults["hero"]["buttonUrl"]), "botão da abertura"),
    }

    story = section("story")
    result["story"] = {
        **texts(story, "story", ["kicker", "title", "intro", "timelineTitle"]),
        "blocks": _items(story.get("blocks"), "blocks", "blocos da história", {"title": "text", "text": "text", "image": "image", "imageAlt": "text"}),
        "timeline": _items(story.get("timeline"), "timeline", "marcos da linha do tempo", {"year": "text", "title": "text", "text": "text", "image": "image"}),
    }

    essence = section("essence")
    values = _list(essence.get("values", defaults["essence"]["values"]), "values", "valores")
    result["essence"] = {
        **texts(essence, "essence", ["kicker", "title", "mission", "vision"]),
        "values": [_text(item, "value", "valor") for item in values],
    }

    differentials = section("differentials")
    result["differentials"] = {
        **texts(differentials, "differentials", ["kicker", "title"]),
        "items": _items(differentials.get("items", defaults["differentials"]["items"]), "items", "diferenciais", {"icon": "icon", "title": "text", "text": "text"}),
    }

    process = section("process")
    result["process"] = {
        **texts(process, "process", ["kicker", "title"]),
        "steps": _items(process.get("steps", defaults["process"]["steps"]), "steps", "etapas", {"title": "text", "text": "text"}),
    }

    team = section("team")
    result["team"] = {
        **texts(team, "team", ["kicker", "title", "welcome", "welcomeSignature"]),
        "members": _items(team.get("members"), "members", "integrantes da equipe", {"name": "text", "role": "text", "bio": "text", "photo": "image"}),
    }

    numbers = section("numbers")
    founded = numbers.get("foundedYear")
    if founded in ("", None):
        founded = None
    else:
        try:
            founded = int(founded)
        except (TypeError, ValueError):
            _bad("Informe o ano de início com 4 números.")
        if founded < 1900 or founded > date.today().year:
            _bad("O ano de início precisa estar entre 1900 e o ano atual.")
    metrics_in = _dict(numbers.get("metrics"), "indicadores")
    metrics = {}
    for key in METRIC_KEYS:
        raw = _dict(metrics_in.get(key), key)
        default = defaults["numbers"]["metrics"][key]
        metric = {"enabled": _flag(raw.get("enabled")), "label": _text(raw.get("label", default["label"]), "label", "nome do indicador") or default["label"]}
        if key in MANUAL_METRICS:
            mode = raw.get("mode", "auto")
            if mode not in {"auto", "manual"}:
                _bad("Escolha se o indicador é automático ou manual.")
            manual = raw.get("value")
            if manual in ("", None):
                manual = None
            else:
                try:
                    manual = int(manual)
                except (TypeError, ValueError):
                    _bad("O valor manual do indicador precisa ser um número inteiro.")
                if manual < 0 or manual > 10_000_000:
                    _bad("O valor manual do indicador precisa ser um número entre 0 e 10 milhões.")
            metric.update({"mode": mode, "value": manual})
        metrics[key] = metric
    result["numbers"] = {**texts(numbers, "numbers", ["kicker", "title"]), "foundedYear": founded, "metrics": metrics}

    gallery = section("gallery")
    result["gallery"] = {
        **texts(gallery, "gallery", ["kicker", "title"]),
        "images": _items(gallery.get("images"), "images", "fotos da galeria", {"url": "image", "caption": "text", "alt": "text"}),
    }

    testimonials = section("testimonials")
    limit = testimonials.get("limit", defaults["testimonials"]["limit"])
    if not isinstance(limit, int) or isinstance(limit, bool) or not 3 <= limit <= 30:
        _bad("Mostre de 3 a 30 avaliações.")
    result["testimonials"] = {**texts(testimonials, "testimonials", ["kicker", "title"]), "limit": limit}

    location = section("location")
    result["location"] = {**texts(location, "location", ["kicker", "title", "text"]), "showMap": _flag(location.get("showMap"))}

    cta = section("cta")
    result["cta"] = {
        **texts(cta, "cta", ["title", "text", "primaryText", "secondaryText"]),
        "primaryUrl": _link(cta.get("primaryUrl", defaults["cta"]["primaryUrl"]), "primeiro botão"),
        "secondaryUrl": _link(cta.get("secondaryUrl", defaults["cta"]["secondaryUrl"]), "segundo botão"),
    }
    return result


def stored_about(saved) -> dict:
    """Conteúdo salvo, completado com o padrão. Um conteúdo antigo ou inválido volta para o padrão."""
    if not isinstance(saved, dict):
        return deepcopy(DEFAULT_ABOUT)
    try:
        return normalize_about(saved)
    except HTTPException:
        return deepcopy(DEFAULT_ABOUT)


def public_about(content: dict) -> dict:
    """Remove da página pública o que está incompleto (marco sem ano, integrante sem nome, foto sem endereço...)."""
    about = deepcopy(content)
    story = about["story"]
    story["blocks"] = [block for block in story["blocks"] if block["text"]]
    story["timeline"] = [item for item in story["timeline"] if item["year"] and item["title"]]
    about["essence"]["values"] = [item for item in about["essence"]["values"] if item]
    about["differentials"]["items"] = [item for item in about["differentials"]["items"] if item["title"]]
    about["process"]["steps"] = [item for item in about["process"]["steps"] if item["title"]]
    about["team"]["members"] = [member for member in about["team"]["members"] if member["name"]]
    about["gallery"]["images"] = [image for image in about["gallery"]["images"] if image["url"]]
    about["numbers"] = {key: about["numbers"][key] for key in ("kicker", "title")}
    return about


def automatic_metrics(connection) -> dict:
    """Indicadores calculados a partir dos pedidos e avaliações reais da loja."""
    valid_orders = """FROM orders o WHERE o.deleted_at IS NULL AND o.status <> 'cancelado'
        AND o.payment_status <> 'reembolsado' AND (o.payment_status='pago' OR o.status IN ('enviado','concluido'))"""
    customers = connection.execute(
        f"SELECT count(DISTINCT COALESCE(o.customer_id::text, lower(o.customer_email))) AS total {valid_orders}"
    ).fetchone()["total"]
    products = connection.execute(
        f"""SELECT COALESCE(sum(CASE WHEN (item->>'quantity') ~ '^[0-9]+$' THEN (item->>'quantity')::int ELSE 0 END),0) AS total
            FROM orders o CROSS JOIN LATERAL jsonb_array_elements(CASE WHEN jsonb_typeof(o.items)='array' THEN o.items ELSE '[]'::jsonb END) item
            WHERE o.deleted_at IS NULL AND o.status <> 'cancelado' AND o.payment_status <> 'reembolsado'
              AND (o.payment_status='pago' OR o.status IN ('enviado','concluido'))"""
    ).fetchone()["total"]
    delivered = connection.execute("SELECT count(*) AS total FROM orders WHERE deleted_at IS NULL AND status='concluido'").fetchone()["total"]
    summary = ReviewRepository(connection).summary()
    return {
        "customers": int(customers or 0),
        "products": int(products or 0),
        "orders": int(delivered or 0),
        "rating": summary["average"] if summary["total"] else None,
        "ratingCount": summary["total"],
    }


def public_metrics(content: dict, automatic: dict) -> list[dict]:
    """Indicadores que a página mostra. Os que estão desligados ou sem informação ficam de fora."""
    numbers = content["numbers"]
    result = []
    for key in METRIC_KEYS:
        metric = numbers["metrics"][key]
        if not metric["enabled"]:
            continue
        if key in MANUAL_METRICS:
            value = metric["value"] if metric["mode"] == "manual" else automatic[key]
        elif key == "years":
            founded = numbers["foundedYear"]
            value = date.today().year - founded if founded else None
        else:
            value = automatic["rating"]
        if not value:
            continue
        entry = {"key": key, "label": metric["label"], "value": value, "decimals": 1 if key == "rating" else 0}
        if key == "rating":
            entry["suffix"] = "/5"
            entry["detail"] = f"em {automatic['ratingCount']} {'avaliação' if automatic['ratingCount'] == 1 else 'avaliações'}"
        if key == "years" and value == 1:
            entry["label"] = metric["label"].replace("anos", "ano")
        result.append(entry)
    return result
