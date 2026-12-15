from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from tests.conftest import signup_user


def test_category_lifecycle_duplicate_and_cascade_soft_delete(client: TestClient):
    owner = signup_user(client, "catowner@example.com")
    inv_id = owner["inventory"]["inventory_id"]

    c1 = client.post(
        f"/v1/inventories/{inv_id}/categories",
        headers=owner["headers"],
        json={"category_name": "Pantry", "category_description": "Dry goods"},
    )
    assert c1.status_code == 201
    cat_id = c1.json()["category_id"]
    assert "deleted_at" not in c1.json()

    # Duplicate category name (case-insensitive) returns 409
    dup = client.post(
        f"/v1/inventories/{inv_id}/categories",
        headers=owner["headers"],
        json={"category_name": "pantry"},
    )
    assert dup.status_code == 409

    # Add item to category
    item = client.post(
        f"/v1/categories/{cat_id}/items",
        headers=owner["headers"],
        json={"name": "Rice", "quantity": 5, "comment": "Basmati"},
    )
    assert item.status_code == 201
    item_id = item.json()["item_id"]

    # Delete category soft-deletes category and hides its items
    del_resp = client.delete(f"/v1/categories/{cat_id}", headers=owner["headers"])
    assert del_resp.status_code == 204

    list_cats = client.get(f"/v1/inventories/{inv_id}/categories", headers=owner["headers"])
    assert list_cats.status_code == 200
    assert list_cats.json()["total"] == 0
    assert list_cats.json()["data"] == []

    assert client.get(f"/v1/categories/{cat_id}/items", headers=owner["headers"]).status_code == 404
    assert client.delete(f"/v1/items/{item_id}", headers=owner["headers"]).status_code == 404

    # Can recreate category with the same name after soft delete
    recreate = client.post(
        f"/v1/inventories/{inv_id}/categories",
        headers=owner["headers"],
        json={"category_name": "Pantry"},
    )
    assert recreate.status_code == 201


def test_item_crud_optimistic_locking_cross_inventory_and_search(client: TestClient):
    owner1 = signup_user(client, "u1@example.com")
    owner2 = signup_user(client, "u2@example.com")
    inv1_id = owner1["inventory"]["inventory_id"]
    inv2_id = owner2["inventory"]["inventory_id"]

    cat1a = client.post(
        f"/v1/inventories/{inv1_id}/categories",
        headers=owner1["headers"],
        json={"category_name": "Tools"},
    ).json()
    cat1b = client.post(
        f"/v1/inventories/{inv1_id}/categories",
        headers=owner1["headers"],
        json={"category_name": "Hardware"},
    ).json()
    cat2 = client.post(
        f"/v1/inventories/{inv2_id}/categories",
        headers=owner2["headers"],
        json={"category_name": "Other"},
    ).json()

    # Create item with SQL injection string & default quantity
    sqli_name = "Hammer' OR '1'='1; --"
    created = client.post(
        f"/v1/categories/{cat1a['category_id']}/items",
        headers=owner1["headers"],
        json={"name": sqli_name},
    )
    assert created.status_code == 201
    item = created.json()
    assert item["quantity"] == 0
    assert item["version"] == 1
    assert item["name"] == sqli_name

    # Search with ?q= and pagination
    client.post(
        f"/v1/categories/{cat1a['category_id']}/items",
        headers=owner1["headers"],
        json={"name": "Screwdriver 100%", "quantity": 3},
    )
    search_pct = client.get(
        f"/v1/categories/{cat1a['category_id']}/items?q=100%25",
        headers=owner1["headers"],
    )
    assert search_pct.status_code == 200
    assert search_pct.json()["total"] == 1
    assert search_pct.json()["data"][0]["name"] == "Screwdriver 100%"

    # Move item to another category in same inventory succeeds and bumps version
    upd1 = client.put(
        f"/v1/items/{item['item_id']}",
        headers=owner1["headers"],
        json={
            "name": "Claw Hammer",
            "quantity": 2,
            "comment": "16oz",
            "category_id": cat1b["category_id"],
            "version": 1,
        },
    )
    assert upd1.status_code == 200
    assert upd1.json()["version"] == 2
    assert upd1.json()["category_id"] == cat1b["category_id"]

    # Optimistic locking conflict with stale version 1
    stale = client.put(
        f"/v1/items/{item['item_id']}",
        headers=owner1["headers"],
        json={
            "name": "Stale Edit",
            "quantity": 9,
            "category_id": cat1b["category_id"],
            "version": 1,
        },
    )
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "VERSION_CONFLICT"

    # Moving item to category in another user's inventory returns 422
    cross_inv = client.put(
        f"/v1/items/{item['item_id']}",
        headers=owner1["headers"],
        json={
            "name": "Claw Hammer",
            "quantity": 2,
            "category_id": cat2["category_id"],
            "version": 2,
        },
    )
    assert cross_inv.status_code == 422
    assert cross_inv.json()["error"]["code"] == "VALIDATION_ERROR"

    # Negative quantity and empty name return 422
    neg = client.post(
        f"/v1/categories/{cat1a['category_id']}/items",
        headers=owner1["headers"],
        json={"name": "Bad", "quantity": -1},
    )
    assert neg.status_code == 422

    blank = client.post(
        f"/v1/categories/{cat1a['category_id']}/items",
        headers=owner1["headers"],
        json={"name": "   ", "quantity": 1},
    )
    assert blank.status_code == 422


def test_concurrent_requests_50_plus(client: TestClient):
    owner = signup_user(client, "concurrent@example.com")
    inv_id = owner["inventory"]["inventory_id"]
    cat = client.post(
        f"/v1/inventories/{inv_id}/categories",
        headers=owner["headers"],
        json={"category_name": "Bulk"},
    ).json()
    cat_id = cat["category_id"]

    def worker(idx: int) -> int:
        r = client.post(
            f"/v1/categories/{cat_id}/items",
            headers=owner["headers"],
            json={"name": f"Item-{idx}", "quantity": idx},
        )
        return r.status_code

    with ThreadPoolExecutor(max_workers=16) as pool:
        statuses = list(pool.map(worker, range(60)))

    assert all(code == 201 for code in statuses)
    listed = client.get(f"/v1/categories/{cat_id}/items?page=1&limit=100", headers=owner["headers"])
    assert listed.status_code == 200
    assert listed.json()["total"] == 60


def test_item_quantity_units_and_validation(client: TestClient):
    owner = signup_user(client, "units@example.com")
    inv_id = owner["inventory"]["inventory_id"]
    cat = client.post(
        f"/v1/inventories/{inv_id}/categories",
        headers=owner["headers"],
        json={"category_name": "Groceries"},
    ).json()
    cat_id = cat["category_id"]

    # Default unit is count
    eggs = client.post(
        f"/v1/categories/{cat_id}/items",
        headers=owner["headers"],
        json={"name": "Eggs", "quantity": 12},
    )
    assert eggs.status_code == 201
    assert eggs.json()["unit"] == "count"
    assert eggs.json()["quantity"] == 12

    # Supports kg, g, ml, l with decimals
    for name, qty, unit in [
        ("Flour", 1.5, "kg"),
        ("Sugar", 500, "g"),
        ("Vanilla", 50, "ml"),
        ("Milk", 2.25, "l"),
    ]:
        r = client.post(
            f"/v1/categories/{cat_id}/items",
            headers=owner["headers"],
            json={"name": name, "quantity": qty, "unit": unit},
        )
        assert r.status_code == 201, r.text
        assert r.json()["unit"] == unit
        assert r.json()["quantity"] == qty

    # Update item unit and quantity
    flour_id = client.get(
        f"/v1/categories/{cat_id}/items?q=Flour", headers=owner["headers"]
    ).json()["data"][0]["item_id"]
    upd = client.put(
        f"/v1/items/{flour_id}",
        headers=owner["headers"],
        json={
            "name": "Flour",
            "quantity": 1500,
            "unit": "g",
            "comment": "Converted to grams",
            "category_id": cat_id,
            "version": 1,
        },
    )
    assert upd.status_code == 200
    assert upd.json()["unit"] == "g"
    assert upd.json()["quantity"] == 1500

    # Invalid unit returns 422
    bad_unit = client.post(
        f"/v1/categories/{cat_id}/items",
        headers=owner["headers"],
        json={"name": "Soda", "quantity": 1, "unit": "oz"},
    )
    assert bad_unit.status_code == 422
    assert bad_unit.json()["error"]["code"] == "VALIDATION_ERROR"
