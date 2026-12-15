import pytest
from fastapi.testclient import TestClient

from app.db.session import create_session
from app.services.permissions import Action, can, get_role
from tests.conftest import signup_user


@pytest.mark.parametrize(
    ("role", "action", "expected"),
    [
        ("owner", "view_inventory", True),
        ("owner", "view_category", True),
        ("owner", "add_category", True),
        ("owner", "update_category", True),
        ("owner", "delete_category", True),
        ("owner", "view_item", True),
        ("owner", "add_item", True),
        ("owner", "update_item", True),
        ("owner", "delete_item", True),
        ("owner", "manage_shares", True),
        ("edit", "view_inventory", True),
        ("edit", "view_category", True),
        ("edit", "add_category", True),
        ("edit", "update_category", True),
        ("edit", "delete_category", True),
        ("edit", "view_item", True),
        ("edit", "add_item", True),
        ("edit", "update_item", True),
        ("edit", "delete_item", True),
        ("edit", "manage_shares", False),
        ("read", "view_inventory", True),
        ("read", "view_category", True),
        ("read", "add_category", False),
        ("read", "update_category", False),
        ("read", "delete_category", False),
        ("read", "view_item", True),
        ("read", "add_item", False),
        ("read", "update_item", False),
        ("read", "delete_item", False),
        ("read", "manage_shares", False),
        (None, "view_inventory", False),
        (None, "add_item", False),
        (None, "manage_shares", False),
    ],
)
def test_can_matrix(role, action: Action, expected: bool):
    assert can(role, action) is expected


def test_get_role_resolution(client: TestClient):
    owner = signup_user(client, "owner@example.com")
    editor = signup_user(client, "editor@example.com")
    reader = signup_user(client, "reader@example.com")
    stranger = signup_user(client, "stranger@example.com")

    inv_id = owner["inventory"]["inventory_id"]
    client.post(
        "/v1/users/me/shares",
        headers=owner["headers"],
        json={"email": "editor@example.com", "permission": "edit"},
    )
    client.post(
        "/v1/users/me/shares",
        headers=owner["headers"],
        json={"email": "reader@example.com", "permission": "read"},
    )

    db = create_session()
    try:
        assert get_role(db, owner["inventory"]["owner_id"], inv_id) == "owner"
        assert get_role(db, editor["inventory"]["owner_id"], inv_id) == "edit"
        assert get_role(db, reader["inventory"]["owner_id"], inv_id) == "read"
        assert get_role(db, stranger["inventory"]["owner_id"], inv_id) is None
        assert get_role(db, owner["inventory"]["owner_id"], 999999) is None
    finally:
        db.close()


def test_permission_matrix_endpoints(client: TestClient):
    owner = signup_user(client, "owner@example.com")
    editor = signup_user(client, "editor@example.com")
    reader = signup_user(client, "reader@example.com")
    outsider = signup_user(client, "outsider@example.com")

    inv_id = owner["inventory"]["inventory_id"]

    edit_share = client.post(
        "/v1/users/me/shares",
        headers=owner["headers"],
        json={"email": "editor@example.com", "permission": "edit"},
    ).json()
    read_share = client.post(
        "/v1/users/me/shares",
        headers=owner["headers"],
        json={"email": "reader@example.com", "permission": "read"},
    ).json()

    cat = client.post(
        f"/v1/inventories/{inv_id}/categories",
        headers=owner["headers"],
        json={"category_name": "Kitchen", "category_description": "Utensils"},
    ).json()
    cat_id = cat["category_id"]

    item = client.post(
        f"/v1/categories/{cat_id}/items",
        headers=owner["headers"],
        json={"name": "Plates", "quantity": 4, "comment": "Ceramic"},
    ).json()
    item_id = item["item_id"]

    # Unauthenticated returns 401 on every resource endpoint
    assert client.get("/v1/users/me/inventory").status_code == 401
    assert client.get(f"/v1/inventories/{inv_id}/categories").status_code == 401
    assert client.post(f"/v1/inventories/{inv_id}/categories", json={"category_name": "X"}).status_code == 401
    assert client.put(f"/v1/categories/{cat_id}", json={"category_name": "X"}).status_code == 401
    assert client.delete(f"/v1/categories/{cat_id}").status_code == 401
    assert client.get(f"/v1/categories/{cat_id}/items").status_code == 401
    assert client.post(f"/v1/categories/{cat_id}/items", json={"name": "X", "quantity": 1}).status_code == 401
    assert client.put(
        f"/v1/items/{item_id}",
        json={"name": "X", "quantity": 1, "category_id": cat_id, "version": 1},
    ).status_code == 401
    assert client.delete(f"/v1/items/{item_id}").status_code == 401
    assert client.get("/v1/users/me/shares").status_code == 401
    assert client.post("/v1/users/me/shares", json={"email": "a@b.com", "permission": "read"}).status_code == 401
    assert client.put(f"/v1/shares/{read_share['share_id']}", json={"permission": "edit"}).status_code == 401
    assert client.delete(f"/v1/shares/{read_share['share_id']}").status_code == 401

    # GET /inventories/{id}/categories
    assert client.get(f"/v1/inventories/{inv_id}/categories", headers=owner["headers"]).status_code == 200
    assert client.get(f"/v1/inventories/{inv_id}/categories", headers=editor["headers"]).status_code == 200
    assert client.get(f"/v1/inventories/{inv_id}/categories", headers=reader["headers"]).status_code == 200
    assert client.get(f"/v1/inventories/{inv_id}/categories", headers=outsider["headers"]).status_code == 404

    # POST /inventories/{id}/categories
    assert client.post(
        f"/v1/inventories/{inv_id}/categories",
        headers=owner["headers"],
        json={"category_name": "OwnerCat"},
    ).status_code == 201
    ed_cat_resp = client.post(
        f"/v1/inventories/{inv_id}/categories",
        headers=editor["headers"],
        json={"category_name": "EditorCat"},
    )
    assert ed_cat_resp.status_code == 201
    assert client.post(
        f"/v1/inventories/{inv_id}/categories",
        headers=reader["headers"],
        json={"category_name": "ReaderCat"},
    ).status_code == 403
    assert client.post(
        f"/v1/inventories/{inv_id}/categories",
        headers=outsider["headers"],
        json={"category_name": "OutsiderCat"},
    ).status_code == 404

    # PUT /categories/{id}
    assert client.put(
        f"/v1/categories/{cat_id}",
        headers=owner["headers"],
        json={"category_name": "Kitchen Updated", "category_description": "All"},
    ).status_code == 200
    assert client.put(
        f"/v1/categories/{cat_id}",
        headers=editor["headers"],
        json={"category_name": "Kitchen By Editor", "category_description": "All"},
    ).status_code == 200
    assert client.put(
        f"/v1/categories/{cat_id}",
        headers=reader["headers"],
        json={"category_name": "Kitchen By Reader"},
    ).status_code == 403
    assert client.put(
        f"/v1/categories/{cat_id}",
        headers=outsider["headers"],
        json={"category_name": "Kitchen By Outsider"},
    ).status_code == 404

    # GET /categories/{id}/items
    assert client.get(f"/v1/categories/{cat_id}/items", headers=owner["headers"]).status_code == 200
    assert client.get(f"/v1/categories/{cat_id}/items", headers=editor["headers"]).status_code == 200
    assert client.get(f"/v1/categories/{cat_id}/items", headers=reader["headers"]).status_code == 200
    assert client.get(f"/v1/categories/{cat_id}/items", headers=outsider["headers"]).status_code == 404

    # POST /categories/{id}/items
    assert client.post(
        f"/v1/categories/{cat_id}/items",
        headers=owner["headers"],
        json={"name": "Bowls", "quantity": 2},
    ).status_code == 201
    ed_item_resp = client.post(
        f"/v1/categories/{cat_id}/items",
        headers=editor["headers"],
        json={"name": "Cups", "quantity": 6},
    )
    assert ed_item_resp.status_code == 201
    assert client.post(
        f"/v1/categories/{cat_id}/items",
        headers=reader["headers"],
        json={"name": "Forks", "quantity": 1},
    ).status_code == 403
    assert client.post(
        f"/v1/categories/{cat_id}/items",
        headers=outsider["headers"],
        json={"name": "Knives", "quantity": 1},
    ).status_code == 404

    # PUT /items/{id}
    assert client.put(
        f"/v1/items/{item_id}",
        headers=reader["headers"],
        json={"name": "Plates", "quantity": 5, "category_id": cat_id, "version": 1},
    ).status_code == 403
    assert client.put(
        f"/v1/items/{item_id}",
        headers=outsider["headers"],
        json={"name": "Plates", "quantity": 5, "category_id": cat_id, "version": 1},
    ).status_code == 404
    assert client.put(
        f"/v1/items/{item_id}",
        headers=owner["headers"],
        json={"name": "Plates", "quantity": 5, "category_id": cat_id, "version": 1},
    ).status_code == 200
    assert client.put(
        f"/v1/items/{item_id}",
        headers=editor["headers"],
        json={"name": "Plates", "quantity": 6, "category_id": cat_id, "version": 2},
    ).status_code == 200

    # DELETE /items/{id}
    assert client.delete(f"/v1/items/{item_id}", headers=reader["headers"]).status_code == 403
    assert client.delete(f"/v1/items/{item_id}", headers=outsider["headers"]).status_code == 404
    assert client.delete(f"/v1/items/{item_id}", headers=editor["headers"]).status_code == 204
    ed_item_id = ed_item_resp.json()["item_id"]
    assert client.delete(f"/v1/items/{ed_item_id}", headers=owner["headers"]).status_code == 204

    # DELETE /categories/{id}
    ed_cat_id = ed_cat_resp.json()["category_id"]
    assert client.delete(f"/v1/categories/{cat_id}", headers=reader["headers"]).status_code == 403
    assert client.delete(f"/v1/categories/{cat_id}", headers=outsider["headers"]).status_code == 404
    assert client.delete(f"/v1/categories/{ed_cat_id}", headers=editor["headers"]).status_code == 204
    assert client.delete(f"/v1/categories/{cat_id}", headers=owner["headers"]).status_code == 204

    # PUT & DELETE /shares/{id}
    target_share_id = read_share["share_id"]
    assert client.put(
        f"/v1/shares/{target_share_id}",
        headers=editor["headers"],
        json={"permission": "edit"},
    ).status_code == 403
    assert client.put(
        f"/v1/shares/{target_share_id}",
        headers=reader["headers"],
        json={"permission": "edit"},
    ).status_code == 403
    assert client.put(
        f"/v1/shares/{target_share_id}",
        headers=outsider["headers"],
        json={"permission": "edit"},
    ).status_code == 404
    assert client.put(
        f"/v1/shares/{target_share_id}",
        headers=owner["headers"],
        json={"permission": "edit"},
    ).status_code == 200

    assert client.delete(f"/v1/shares/{target_share_id}", headers=editor["headers"]).status_code == 403
    assert client.delete(f"/v1/shares/{target_share_id}", headers=reader["headers"]).status_code == 403
    assert client.delete(f"/v1/shares/{target_share_id}", headers=outsider["headers"]).status_code == 404
    assert client.delete(f"/v1/shares/{target_share_id}", headers=owner["headers"]).status_code == 204
    assert client.delete(f"/v1/shares/{edit_share['share_id']}", headers=owner["headers"]).status_code == 204
