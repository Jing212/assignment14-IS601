import uuid

import pytest
import requests
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e

PASSWORD = "SecurePass123!"


def _create_user_and_token(base_url: str) -> dict:
    suffix = uuid.uuid4().hex[:10]
    user = {
        "username": f"user_{suffix}",
        "email": f"user_{suffix}@example.com",
        "first_name": "Test",
        "last_name": "User",
        "password": PASSWORD,
        "confirm_password": PASSWORD,
    }
    resp = requests.post(f"{base_url}auth/register", json=user, timeout=10)
    assert resp.status_code == 201, resp.text
    login = requests.post(
        f"{base_url}auth/login",
        json={"username": user["username"], "password": PASSWORD},
        timeout=10,
    )
    assert login.status_code == 200, login.text
    return {"user": user, "tokens": login.json()}


def _login_in_browser(page: Page, base_url: str, session: dict):
    """Store the JWT in localStorage the same way login.html does."""
    tokens = session["tokens"]
    page.goto(f"{base_url}login")
    page.evaluate(
        """(t) => {
            localStorage.setItem('access_token', t.access_token);
            localStorage.setItem('refresh_token', t.refresh_token);
            localStorage.setItem('username', t.username);
        }""",
        tokens,
    )


def _add_calculation(page: Page, calc_type: str, inputs: str):
    page.select_option("#calcType", calc_type)
    page.fill("#calcInputs", inputs)
    page.click("#calculationForm button[type=submit]")


@pytest.fixture
def session(fastapi_server: str) -> dict:
    return _create_user_and_token(fastapi_server)


@pytest.fixture
def dashboard(page: Page, fastapi_server: str, session: dict) -> Page:
    _login_in_browser(page, fastapi_server, session)
    page.goto(f"{fastapi_server}dashboard")
    return page


# ---------------------------------------------------------------- positive --
def test_add_and_browse_calculation(dashboard: Page):
    _add_calculation(dashboard, "addition", "10, 5")
    expect(dashboard.locator("#successMessage")).to_contain_text("15")
    row = dashboard.locator("#calculationsTable tr", has_text="Addition")
    expect(row).to_have_count(1)
    expect(row).to_contain_text("10, 5")
    expect(row).to_contain_text("15")


def test_read_calculation(dashboard: Page):
    _add_calculation(dashboard, "multiplication", "3, 4")
    row = dashboard.locator("#calculationsTable tr", has_text="Multiplication")
    row.get_by_role("link", name="View").click()
    dashboard.wait_for_url("**/dashboard/view/*")
    expect(dashboard.locator("#calculationCard")).to_be_visible()
    expect(dashboard.locator("#calcDetails")).to_contain_text("12")


def test_edit_calculation(dashboard: Page, fastapi_server: str, session: dict):
    _add_calculation(dashboard, "addition", "1, 2")
    row = dashboard.locator("#calculationsTable tr", has_text="Addition")
    row.get_by_role("link", name="Edit").click()
    dashboard.wait_for_url("**/dashboard/edit/*")
    expect(dashboard.locator("#editCard")).to_be_visible()

    dashboard.fill("#calcInputs", "20, 30")
    dashboard.click("#editCalculationForm button[type=submit]")

    headers = {"Authorization": f"Bearer {session['tokens']['access_token']}"}
    dashboard.wait_for_timeout(1500)
    calcs = requests.get(f"{fastapi_server}calculations", headers=headers, timeout=10).json()
    assert len(calcs) == 1
    assert calcs[0]["inputs"] == [20, 30]
    assert calcs[0]["result"] == 50


def test_delete_calculation(dashboard: Page):
    _add_calculation(dashboard, "subtraction", "9, 4")
    row = dashboard.locator("#calculationsTable tr", has_text="Subtraction")
    expect(row).to_have_count(1)

    dashboard.once("dialog", lambda dialog: dialog.accept())
    row.get_by_role("button", name="Delete").click()
    expect(dashboard.locator("#calculationsTable tr", has_text="Subtraction")).to_have_count(0)


# ---------------------------------------------------------------- negative --
def test_add_with_invalid_input_shows_error(dashboard: Page):
    _add_calculation(dashboard, "addition", "abc")
    expect(dashboard.locator("#errorMessage")).to_contain_text("at least two valid numbers")
    expect(dashboard.locator("#calculationsTable tr", has_text="Addition")).to_have_count(0)


def test_add_division_by_zero_shows_error(dashboard: Page):
    _add_calculation(dashboard, "division", "10, 0")
    expect(dashboard.locator("#errorAlert")).to_be_visible()
    expect(dashboard.locator("#calculationsTable tr", has_text="Division")).to_have_count(0)


def test_dashboard_without_login_redirects_to_login(page: Page, fastapi_server: str):
    page.goto(f"{fastapi_server}login")
    page.evaluate("localStorage.clear()")
    page.goto(f"{fastapi_server}dashboard")
    page.wait_for_url("**/login")


def test_api_requires_token(fastapi_server: str):
    resp = requests.get(f"{fastapi_server}calculations", timeout=10)
    assert resp.status_code == 401


def test_cannot_access_another_users_calculation(fastapi_server: str, session: dict):
    headers_a = {"Authorization": f"Bearer {session['tokens']['access_token']}"}
    created = requests.post(
        f"{fastapi_server}calculations",
        json={"type": "addition", "inputs": [1, 2]},
        headers=headers_a,
        timeout=10,
    ).json()

    other = _create_user_and_token(fastapi_server)
    headers_b = {"Authorization": f"Bearer {other['tokens']['access_token']}"}
    for method in (requests.get, requests.delete):
        resp = method(f"{fastapi_server}calculations/{created['id']}", headers=headers_b, timeout=10)
        assert resp.status_code == 404
