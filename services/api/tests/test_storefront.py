from types import SimpleNamespace

from app.modules.shopping import storefront as module


def test_biriyani_only_bundles_complete_nearby_stock(monkeypatch):
    products = {
        "basmati rice": [{"id": "rice"}],
        "ghee": [{"id": "ghee"}],
        "garam masala": [{"id": "spice"}],
    }
    monkeypatch.setattr(module, "catalogue", lambda db, user, q, limit: products.get(q, []))
    stock = [("complete", "rice", 1000), ("complete", "ghee", 1000),
             ("complete", "spice", 1000), ("partial", "rice", 1000),
             ("partial", "ghee", 999), ("partial", "spice", 1000)]
    offers = [SimpleNamespace(store_id=store, product_id=product, available_milli=qty)
              for store, product, qty in stock]
    facts = {(store, product): {"store_name": store, "distance_km": 2, "unit_price_paise": 123}
             for store, product, _ in stock}
    monkeypatch.setattr(module, "offers", lambda *args: (offers, facts))

    result = module.storefront(None, None, " Biriyani ", 12.9, 77.6)

    assert result["corrected_query"] == "biryani"
    assert [combo["store_id"] for combo in result["combos"]] == ["complete"]
    assert result["combos"][0]["total_paise"] == 369
    assert not module.storefront(None, None, "biryani", None, None)["combos"]

    offers.pop(2)
    result = module.storefront(None, None, "biryani", 12.9, 77.6)
    assert not result["combos"]
    assert {item["id"] for item in result["items"]} == {"rice", "ghee", "spice"}
