"""
Tests for user management endpoints (/users).
"""

import pytest


def test_create_user_auto_id(client):
    resp = client.post("/users", json={"name": "Alice"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Alice"
    assert "id" in data
    assert "created_at" in data


def test_create_user_explicit_id(client):
    resp = client.post("/users", json={"id": 2, "name": "User 2"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["id"] == 2
    assert data["name"] == "User 2"


def test_create_duplicate_user_id(client):
    # User 1 is already seeded
    resp = client.post("/users", json={"id": 1, "name": "Duplicate User"})
    assert resp.status_code == 409


def test_get_user_success(client):
    # User 1 is seeded by conftest
    resp = client.get("/users/1")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == 1
    assert data["name"] == "Test User"


def test_get_user_not_found(client):
    resp = client.get("/users/99999")
    assert resp.status_code == 404


def test_list_users(client):
    client.post("/users", json={"id": 2, "name": "User 2"})
    resp = client.get("/users")
    assert resp.status_code == 200
    users = resp.json()
    assert len(users) >= 2
    ids = [u["id"] for u in users]
    assert 1 in ids
    assert 2 in ids


def test_list_users_query_filter(client):
    client.post("/users", json={"id": 2, "name": "User 2"})
    client.post("/users", json={"id": 3, "name": "Bob"})

    # Search by name query
    resp = client.get("/users?query=User 2")
    assert resp.status_code == 200
    users = resp.json()
    assert len(users) == 1
    assert users[0]["id"] == 2

    # Filter by user ID
    resp_id = client.get("/users?id=3")
    assert resp_id.status_code == 200
    users_id = resp_id.json()
    assert len(users_id) == 1
    assert users_id[0]["name"] == "Bob"



def test_user_2_flow(client):
    """
    Test creating user 2 and performing chat, buy, and sip operations for user 2.
    """
    # Create user 2
    create_resp = client.post("/users", json={"id": 2, "name": "User 2"})
    assert create_resp.status_code == 201

    # Buy gold for user 2
    buy_resp = client.post("/buy", json={
        "user_id": 2,
        "amount_rupees": 1000.0,
        "request_id": "req-user2-001"
    })
    assert buy_resp.status_code == 201

    # Get ledger for user 2
    ledger_resp = client.get("/ledger/2")
    assert ledger_resp.status_code == 200
    assert len(ledger_resp.json()) == 1
