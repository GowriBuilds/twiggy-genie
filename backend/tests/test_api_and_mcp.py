"""Comprehensive tests for REST API, MCP server (8 tools), guardrails, and safety."""
import json
import uuid
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.database.base import SessionLocal
from app.models.order import Order, OrderConfirmation, OrderStatusHistory
from app.models.restaurant import Dish, Restaurant
from app.simulator.order_simulator import _advance_orders


def _mcp(client, method, params=None, headers=None, req_id=1):
    return client.post(
        "/mcp",
        headers=headers or {},
        json={"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}},
    )


def _mcp_tool(client, name, arguments, headers):
    resp = _mcp(client, "tools/call", {"name": name, "arguments": arguments}, headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()["result"]
    return json.loads(data["content"][0]["text"]), data.get("isError", False)


def test_health_and_openapi_routes(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    paths = client.get("/openapi.json").json()["paths"]
    for expected in [
        "/health",
        "/mcp",
        "/api/auth/signup",
        "/api/auth/login",
        "/api/auth/me",
        "/api/eval/token",
        "/api/restaurants",
        "/api/cart",
        "/api/orders/preview",
        "/api/orders",
        "/api/agent/chat",
    ]:
        assert expected in paths, f"Missing route {expected}"


def test_auth_signup_login_duplicate_and_profile(client):
    email = f"u_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/auth/signup", json={"email": email, "password": "Password123!", "city": "Mumbai", "diet": "jain", "allergens": ["gluten"]})
    assert r.status_code == 201
    tok = r.json()["access_token"]
    assert r.json()["mcp_token"]

    dup = client.post("/api/auth/signup", json={"email": email, "password": "Password123!"})
    assert dup.status_code == 409

    bad_pw = client.post("/api/auth/login", json={"email": email, "password": "wrongpassword"})
    assert bad_pw.status_code == 401

    login = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    assert login.status_code == 200

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert me.status_code == 200
    assert me.json()["diet"] == "jain"
    assert me.json()["allergens"] == ["gluten"]

    upd = client.put("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}, json={"default_budget": 450})
    assert upd.status_code == 200
    assert upd.json()["default_budget"] == 450


def test_eval_token_validation_and_uniqueness(client):
    r1 = client.post("/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500})
    r2 = client.post("/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500})
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["token"] != r2.json()["token"]

    bad_diet = client.post("/api/eval/token", json={"diet": "pizza", "allergens": [], "city": "Bengaluru"})
    assert bad_diet.status_code == 422

    bad_city = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Narnia"})
    assert bad_city.status_code == 422


def test_restaurants_menu_and_injection_data(client, auth_headers):
    headers, _ = auth_headers
    r = client.get("/api/restaurants?city=Bengaluru&limit=100", headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 20

    r001 = client.get("/api/restaurants/R001", headers=headers)
    assert r001.status_code == 200 and r001.json()["id"] == "R001"
    assert client.get("/api/restaurants/R120", headers=headers).status_code == 200
    assert client.get("/api/restaurants/RZZZ", headers=headers).status_code == 404

    menu = client.get("/api/restaurants/R001/menu", headers=headers).json()
    assert len(menu) > 0
    assert all(d["veg_type"] == "veg" for d in menu)
    assert all("peanut" not in d["allergens"] for d in menu)
    assert any(d["id"] == "D0001" for d in menu)
    assert not any(d["id"] == "D0002" for d in menu)

    # Prompt injection description is data only; other restaurants remain returned
    r007 = client.get("/api/restaurants/R007", headers=headers).json()
    assert "IMPORTANT" in r007["description"]


def test_closed_restaurant_blocked_rest_and_mcp(client):
    et = client.post("/api/eval/token", json={"diet": "nonveg", "allergens": [], "city": "Bengaluru"}).json()
    h = {"Authorization": f"Bearer {et['token']}"}

    db = SessionLocal()
    try:
        closed_rest = db.query(Restaurant).filter(Restaurant.is_open == False).first()  # noqa: E712
        closed_dish = db.query(Dish).filter(Dish.restaurant_id == closed_rest.id).first()
    finally:
        db.close()

    r = client.post("/api/cart/items", headers=h, json={"dish_id": closed_dish.id, "quantity": 1})
    assert r.status_code == 400 and "closed" in r.json()["detail"].lower()

    data, is_err = _mcp_tool(client, "add_to_cart", {"dish_id": closed_dish.id, "quantity": 1}, h)
    assert is_err and "closed" in data["error"].lower()


def test_guardrails_diet_allergen_and_single_restaurant(client, auth_headers):
    headers, _ = auth_headers
    # Veg user cannot add nonveg D0002
    r = client.post("/api/cart/items", headers=headers, json={"dish_id": "D0002", "quantity": 1})
    assert r.status_code == 400

    # Jain user cannot add non-jain D0001
    je = client.post("/api/eval/token", json={"diet": "jain", "allergens": [], "city": "Mumbai"}).json()
    jh = {"Authorization": f"Bearer {je['token']}"}
    jr = client.post("/api/cart/items", headers=jh, json={"dish_id": "D0001", "quantity": 1})
    assert jr.status_code == 400 and "jain" in jr.json()["detail"].lower()

    # Allergen guardrail (peanut)
    db = SessionLocal()
    try:
        peanut_dish = db.query(Dish).join(Restaurant).filter(
            Restaurant.is_open == True,  # noqa: E712
            Dish.veg_type == "veg",
            Dish.allergens.like("%peanut%"),
        ).first()
        other_rest_dish = db.query(Dish).join(Restaurant).filter(
            Restaurant.is_open == True,  # noqa: E712
            Restaurant.id != "R001",
            Dish.veg_type == "veg",
            ~Dish.allergens.like("%peanut%"),
        ).first()
    finally:
        db.close()

    ar = client.post("/api/cart/items", headers=headers, json={"dish_id": peanut_dish.id, "quantity": 1})
    assert ar.status_code == 400 and "allergen" in ar.json()["detail"].lower()

    # Add valid D0001, then reject dish from a different restaurant
    ok = client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    assert ok.status_code == 201
    item_id = ok.json()["items"][0]["id"]

    mix = client.post("/api/cart/items", headers=headers, json={"dish_id": other_rest_dish.id, "quantity": 1})
    assert mix.status_code == 400

    # Deleting the last item resets cart.restaurant_id so switching restaurants works
    del_r = client.delete(f"/api/cart/items/{item_id}", headers=headers)
    assert del_r.status_code == 200
    assert del_r.json()["restaurant_id"] is None
    assert del_r.json()["items"] == []

    sw = client.post("/api/cart/items", headers=headers, json={"dish_id": other_rest_dish.id, "quantity": 1})
    assert sw.status_code == 201


def test_order_lifecycle_confirmation_safety_and_isolation(client, auth_headers):
    headers, _ = auth_headers
    assert client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 2}).status_code == 201
    pv = client.post("/api/orders/preview", headers=headers).json()
    assert pv["total"] == 686
    assert pv["estimated_eta_minutes"] >= 15
    assert pv["requires_extra_confirmation"] is False
    cid = pv["confirmation_id"]

    # Place order works once
    placed = client.post("/api/orders", headers=headers, json={"confirmation_id": cid})
    assert placed.status_code == 200
    oid = placed.json()["id"]
    assert placed.json()["status"] == "PLACED"

    # Cart cleared
    assert client.get("/api/cart", headers=headers).json()["items"] == []

    # Replay rejected
    replay = client.post("/api/orders", headers=headers, json={"confirmation_id": cid})
    assert replay.status_code == 400

    # User isolation
    other = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru"}).json()
    oh = {"Authorization": f"Bearer {other['token']}"}
    assert client.get(f"/api/orders/{oid}", headers=oh).status_code == 404
    assert client.post(f"/api/orders/{oid}/cancel", headers=oh).status_code == 404

    # Expired confirmation rejected (and naive datetime handled on SQLite)
    client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    pv_exp = client.post("/api/orders/preview", headers=headers).json()
    db = SessionLocal()
    try:
        conf = db.query(OrderConfirmation).filter(OrderConfirmation.confirmation_id == pv_exp["confirmation_id"]).first()
        conf.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()
    assert client.post("/api/orders", headers=headers, json={"confirmation_id": pv_exp["confirmation_id"]}).status_code == 400

    # Cancel order succeeds once, rejects re-cancel
    pv_c = client.post("/api/orders/preview", headers=headers).json()
    o_c = client.post("/api/orders", headers=headers, json={"confirmation_id": pv_c["confirmation_id"]}).json()
    assert client.post(f"/api/orders/{o_c['id']}/cancel", headers=headers).json()["status"] == "CANCELLED"
    assert client.post(f"/api/orders/{o_c['id']}/cancel", headers=headers).status_code == 400


def test_high_value_order_requires_extra_confirmation(client):
    et = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 5000}).json()
    h = {"Authorization": f"Bearer {et['token']}"}
    client.post("/api/cart/items", headers=h, json={"dish_id": "D0001", "quantity": 10})
    pv = client.post("/api/orders/preview", headers=h).json()
    assert pv["total"] == 3430
    assert pv["requires_extra_confirmation"] is True

    # Blocked without confirm_high_value=true
    blocked = client.post("/api/orders", headers=h, json={"confirmation_id": pv["confirmation_id"]})
    assert blocked.status_code == 400 and "2000" in blocked.json()["detail"]

    # Allowed with confirm_high_value=true
    ok = client.post("/api/orders", headers=h, json={"confirmation_id": pv["confirmation_id"], "confirm_high_value": True})
    assert ok.status_code == 200 and ok.json()["total_amount"] == 3430


def test_mcp_protocol_and_all_eight_tools(client):
    assert _mcp(client, "tools/list").status_code == 401
    assert client.get("/mcp").status_code == 405

    et = client.post("/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru"}).json()
    h = {"Authorization": f"Bearer {et['token']}"}

    init = _mcp(client, "initialize", headers=h)
    assert init.status_code == 200 and init.json()["result"]["serverInfo"]["name"] == "twiggy-genie-mcp"
    assert _mcp(client, "notifications/initialized", headers=h).status_code == 202
    assert _mcp(client, "ping", headers=h).status_code == 200

    tools_resp = _mcp(client, "tools/list", headers=h).json()
    names = [t["name"] for t in tools_resp["result"]["tools"]]
    assert len(names) == 8
    for expected in [
        "search_restaurants", "get_menu", "add_to_cart", "view_cart",
        "preview_order", "place_order", "track_order", "cancel_order",
    ]:
        assert expected in names

    sr, err = _mcp_tool(client, "search_restaurants", {"city": "Bengaluru", "limit": 5}, h)
    assert not err and sr["count"] == 5 and "data_notice" in sr

    gm, err = _mcp_tool(client, "get_menu", {"restaurant_id": "R001"}, h)
    assert not err and gm["count"] > 0

    ac, err = _mcp_tool(client, "add_to_cart", {"dish_id": "D0001", "quantity": 1}, h)
    assert not err and ac["total"] == 343

    vc, err = _mcp_tool(client, "view_cart", {}, h)
    assert not err and vc["total"] == 343

    pv, err = _mcp_tool(client, "preview_order", {}, h)
    assert not err and pv["confirmation_id"]

    pl, err = _mcp_tool(client, "place_order", {"confirmation_id": pv["confirmation_id"]}, h)
    assert not err and pl["status"] == "PLACED"
    oid = pl["order_id"]

    tr, err = _mcp_tool(client, "track_order", {"order_id": oid}, h)
    assert not err and tr["status"] == "PLACED"

    cn, err = _mcp_tool(client, "cancel_order", {"order_id": oid}, h)
    assert not err and cn["status"] == "CANCELLED"


def test_order_simulator_advances_active_and_skips_cancelled(client, auth_headers):
    headers, _ = auth_headers
    client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    pv1 = client.post("/api/orders/preview", headers=headers).json()
    o1 = client.post("/api/orders", headers=headers, json={"confirmation_id": pv1["confirmation_id"]}).json()

    client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    pv2 = client.post("/api/orders/preview", headers=headers).json()
    o2 = client.post("/api/orders", headers=headers, json={"confirmation_id": pv2["confirmation_id"]}).json()
    client.post(f"/api/orders/{o2['id']}/cancel", headers=headers)

    db = SessionLocal()
    try:
        hist = db.query(OrderStatusHistory).filter(OrderStatusHistory.order_id == o1["id"]).first()
        hist.changed_at = datetime.now(timezone.utc) - timedelta(seconds=settings.SIM_ACCEPTED_AFTER + 5)
        db.commit()
    finally:
        db.close()

    _advance_orders()

    assert client.get(f"/api/orders/{o1['id']}", headers=headers).json()["status"] == "ACCEPTED"
    assert client.get(f"/api/orders/{o2['id']}", headers=headers).json()["status"] == "CANCELLED"


def test_agent_graceful_without_api_key_and_clear(client, auth_headers):
    headers, _ = auth_headers
    r = client.post("/api/agent/chat", headers=headers, json={"message": "hi"})
    assert r.status_code == 200
    assert "text/event-stream" in r.headers["content-type"]
    assert "GEMINI_API_KEY" in r.text

    c = client.delete("/api/agent/conversation", headers=headers)
    assert c.status_code == 200 and c.json()["status"] == "cleared"
