"""Market-to-account assignments on the active profile."""
from src.core.data import documents
from src.core.markets import get_market, markets


def category_key(category: str) -> str:
    key = category.strip().split("/", 1)[0]
    if not key or not key.isascii() or not key.replace("-", "").replace("_", "").isalnum():
        raise ValueError("Categoría inválida.")
    return key


def read(category: str) -> dict:
    return documents("language_destinations").get(category_key(category)) or {}


def account_identity(accounts: list[dict], platform: str, target_id: str) -> dict | None:
    return next((a for a in accounts if a["platform"] == platform and str(a.get("target_id")) == target_id), None)


async def save(category: str, inputs: dict, accounts: list[dict]) -> dict:
    data: dict[str, list] = {}
    identities = set()
    current = read(category)
    for name, targets in inputs.items():
        locale = get_market(name).locale
        if locale in data:
            raise ValueError("El idioma está repetido.")
        data[locale] = []
        for target in targets:
            identity = (target["platform"], target["target_id"])
            if identity in identities:
                raise ValueError("Cada cuenta debe pertenecer a un solo idioma de esta categoría.")
            if not account_identity(accounts, *identity) and target not in current.get(locale, []):
                raise ValueError("Selecciona una cuenta vinculada en Canales.")
            identities.add(identity)
            data[locale].append(target)
    await documents("language_destinations").aput(category_key(category), data)
    return data


def options(category: str, accounts: list[dict]) -> dict:
    return {
        "category": category_key(category),
        "markets": [{"locale": market.locale, "name": market.name} for market in markets()],
        "assignments": read(category),
        "accounts": [{"platform": a["platform"], "target_id": str(a["target_id"]),
                      "account_alias": a["alias"], "display_name": a.get("name") or a["alias"],
                      "status": a.get("status")}
                     for a in accounts if a.get("target_id")],
    }
