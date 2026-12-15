from fastapi.testclient import TestClient

from tests.conftest import signup_user


def test_sharing_rules_and_immediate_effect(client: TestClient):
    alice = signup_user(client, "alice@example.com")
    bob = signup_user(client, "bob@example.com")
    charlie = signup_user(client, "charlie@example.com")

    alice_inv_id = alice["inventory"]["inventory_id"]
    bob_inv_id = bob["inventory"]["inventory_id"]

    cat = client.post(
        f"/v1/inventories/{alice_inv_id}/categories",
        headers=alice["headers"],
        json={"category_name": "Garage"},
    ).json()

    # Cannot share with self (422)
    self_share = client.post(
        "/v1/users/me/shares",
        headers=alice["headers"],
        json={"email": "alice@example.com", "permission": "edit"},
    )
    assert self_share.status_code == 422

    # Non-existent email returns 404
    missing = client.post(
        "/v1/users/me/shares",
        headers=alice["headers"],
        json={"email": "nobody@example.com", "permission": "read"},
    )
    assert missing.status_code == 404

    # Invalid permission returns 422
    bad_perm = client.post(
        "/v1/users/me/shares",
        headers=alice["headers"],
        json={"email": "bob@example.com", "permission": "admin"},
    )
    assert bad_perm.status_code == 422

    # Share Alice's inventory with Bob (edit)
    share_resp = client.post(
        "/v1/users/me/shares",
        headers=alice["headers"],
        json={"email": "bob@example.com", "permission": "edit"},
    )
    assert share_resp.status_code == 201
    share_id = share_resp.json()["share_id"]

    # Duplicate share returns 409
    dup_share = client.post(
        "/v1/users/me/shares",
        headers=alice["headers"],
        json={"email": "bob@example.com", "permission": "read"},
    )
    assert dup_share.status_code == 409

    # Bob shares his own inventory with Charlie so we verify role=owner vs role=recipient filtering
    client.post(
        "/v1/users/me/shares",
        headers=bob["headers"],
        json={"email": "charlie@example.com", "permission": "read"},
    )

    bob_owned_shares = client.get("/v1/users/me/shares?role=owner", headers=bob["headers"]).json()
    assert bob_owned_shares["total"] == 1
    assert bob_owned_shares["data"][0]["inventory_id"] == bob_inv_id

    bob_received_shares = client.get("/v1/users/me/shares?role=recipient", headers=bob["headers"]).json()
    assert bob_received_shares["total"] == 1
    assert bob_received_shares["data"][0]["inventory_id"] == alice_inv_id

    # Bob can currently write to Alice's inventory
    item_ok = client.post(
        f"/v1/categories/{cat['category_id']}/items",
        headers=bob["headers"],
        json={"name": "Wrench", "quantity": 1},
    )
    assert item_ok.status_code == 201

    # Alice downgrades Bob from edit to read -> takes effect immediately with Bob's existing token
    downgrade = client.put(
        f"/v1/shares/{share_id}",
        headers=alice["headers"],
        json={"permission": "read"},
    )
    assert downgrade.status_code == 200

    item_forbidden = client.post(
        f"/v1/categories/{cat['category_id']}/items",
        headers=bob["headers"],
        json={"name": "Pliers", "quantity": 1},
    )
    assert item_forbidden.status_code == 403

    # Bob can still read
    assert client.get(f"/v1/categories/{cat['category_id']}/items", headers=bob["headers"]).status_code == 200

    # Alice revokes Bob's share -> next request returns 404 immediately
    revoke = client.delete(f"/v1/shares/{share_id}", headers=alice["headers"])
    assert revoke.status_code == 204
    assert client.get(f"/v1/categories/{cat['category_id']}/items", headers=bob["headers"]).status_code == 404


def test_recipient_can_rename_shared_inventory(client: TestClient):
    alice = signup_user(client, "alice_rename@example.com")
    bob = signup_user(client, "bob_rename@example.com")
    charlie = signup_user(client, "charlie_rename@example.com")

    share = client.post(
        "/v1/users/me/shares",
        headers=alice["headers"],
        json={"email": "bob_rename@example.com", "permission": "read"},
    ).json()
    share_id = share["share_id"]
    assert share["custom_name"] is None

    # Recipient (even with read-only permission) can rename their shared inventory
    renamed = client.put(
        f"/v1/shares/{share_id}/name",
        headers=bob["headers"],
        json={"custom_name": "Alice's Kitchen"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["custom_name"] == "Alice's Kitchen"

    # Listed in recipient shares with custom_name
    rec_list = client.get("/v1/users/me/shares?role=recipient", headers=bob["headers"]).json()
    assert rec_list["data"][0]["custom_name"] == "Alice's Kitchen"

    # Owner cannot overwrite recipient's custom name (403)
    owner_try = client.put(
        f"/v1/shares/{share_id}/name",
        headers=alice["headers"],
        json={"custom_name": "Forced Name"},
    )
    assert owner_try.status_code == 403

    # Unrelated user gets 404
    stranger_try = client.put(
        f"/v1/shares/{share_id}/name",
        headers=charlie["headers"],
        json={"custom_name": "Nope"},
    )
    assert stranger_try.status_code == 404

    # Clearing custom name (whitespace/empty) resets to None
    cleared = client.put(
        f"/v1/shares/{share_id}/name",
        headers=bob["headers"],
        json={"custom_name": "   "},
    )
    assert cleared.status_code == 200
    assert cleared.json()["custom_name"] is None
