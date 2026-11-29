"""Search sellable products and assemble same-store ingredient bundles."""
from difflib import get_close_matches

from sqlalchemy import text

from .live import catalogue, offers
from .discovery import expand_query, public_product, semantic, EncoderUnavailable


RECIPES = {
    "biryani": ("basmati rice", "ghee", "garam masala"),
}
RECIPE_ALIASES = {"biriyani": "biryani", "biriani": "biryani", "briyani": "biryani"}


def storefront(db, customer_id, query, lat, lon):
    term = " ".join(query.lower().split())
    recipe = RECIPE_ALIASES.get(term, term)
    ingredients = RECIPES.get(recipe, ())
    products = catalogue(db, customer_id, recipe, 40)
    if term and not ingredients:
        matches = {p["id"]: p for p in products}
        for alias in expand_query(term)[1:]:
            for product in catalogue(db, customer_id, alias, 20):
                matches.setdefault(product["id"], product)
        products = list(matches.values())[:40]
    if term and not products and not ingredients and term.isascii() and len(term) >= 4:
        # Correct to an existing catalogue word only after the original query misses.
        words = db.execute(text("""
            SELECT DISTINCT word FROM public.products p
            CROSS JOIN LATERAL regexp_split_to_table(lower(p.name), '[^a-z0-9]+') AS words(word)
            WHERE length(word) BETWEEN :minimum AND :maximum
            ORDER BY word LIMIT 5000
        """), {"minimum": max(3, len(term) - 2), "maximum": len(term) + 2}).scalars()
        matches = get_close_matches(term, words, n=1, cutoff=.8)
        if matches:
            corrected = catalogue(db, customer_id, matches[0], 40)
            if corrected:
                recipe, products = matches[0], corrected
    if term and not products and not ingredients:
        try:
            products = [public_product(row) for row in semantic(db, term, 20)]
        except EncoderUnavailable:
            pass

    groups = [catalogue(db, customer_id, ingredient, 25) for ingredient in ingredients]
    result = {"corrected_query": recipe if recipe != term else None,
              "recipe": recipe if ingredients else None, "items": products, "combos": [],"stores":[]}
    if lat is None or lon is None:
        return result

    by_id = {p["id"]: p for p in products}
    for group in groups:
        by_id.update({p["id"]: p for p in group})
    available, facts = offers(db, list(by_id), lat, lon)
    stores = {}
    best = {}
    for offer in available:
        if offer.available_milli < 1000:
            continue
        fact = facts[offer.store_id, offer.product_id]
        item = {**by_id[offer.product_id], **fact}
        stores.setdefault(offer.store_id, {})[offer.product_id] = item
        current = best.get(offer.product_id)
        if current is None or (item["distance_km"], item["unit_price_paise"]) < (
                current["distance_km"], current["unit_price_paise"]):
            best[offer.product_id] = item
    result["items"] = [best[p["id"]] for p in products if p["id"] in best]
    if not term:
        local_stores=[{"name":next(iter(stock.values()))["store_name"],
                       "distance_km":next(iter(stock.values()))["distance_km"]}
                      for stock in stores.values()]
        result["stores"]=sorted(local_stores,key=lambda s:(s["distance_km"],s["name"]))[:6]
    if not groups:
        return result

    combos = []
    for store_id, stock in stores.items():
        lines = []
        for group in groups:
            candidates = [stock[p["id"]] for p in group
                          if p["id"] in stock and all(line["id"] != p["id"] for line in lines)]
            if not candidates:
                break
            lines.append(min(candidates, key=lambda item: (item["unit_price_paise"], item["id"])))
        if len(lines) == len(groups):
            combos.append({"store_id": store_id, "store_name": lines[0]["store_name"],
                           "distance_km": lines[0]["distance_km"], "items": lines,
                           "total_paise": sum(line["unit_price_paise"] for line in lines)})
    result["combos"] = sorted(combos, key=lambda combo: (
        combo["distance_km"], combo["total_paise"], combo["store_id"]))[:8]
    if not result["combos"]:
        # Offer individual ingredients when the customer would need multiple stores.
        matched = {item["id"]: item for item in result["items"]}
        for group in groups:
            for product in group:
                if product["id"] in best:
                    matched.setdefault(product["id"], best[product["id"]])
        result["items"] = list(matched.values())[:40]
    return result
