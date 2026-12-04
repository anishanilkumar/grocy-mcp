"""Server construction and the tool surface it exposes."""

import pytest

from grocy_mcp.__main__ import parse_args
from grocy_mcp.server import build_server

EXPECTED_TOOLS = {
    # stock
    "list_stock", "expiring_soon", "out_of_stock", "below_min_stock",
    "list_stock_entries", "product_details", "stock_history", "add_stock",
    "consume_product", "open_product", "correct_stock", "transfer_stock",
    "edit_stock_entry", "undo_transaction",
    # catalog
    "search_products", "get_conventions", "create_product", "update_product",
    "add_barcode", "remove_barcode", "delete_product",
    # shopping list
    "list_shopping_list", "add_to_shopping_list", "remove_from_shopping_list",
    "check_off_shopping_item", "add_missing_to_shopping_list",
    "clear_shopping_list",
}


@pytest.mark.anyio
async def test_every_tool_is_registered():
    server = build_server()
    names = {t.name for t in await server.list_tools()}
    assert names == EXPECTED_TOOLS


@pytest.mark.anyio
async def test_every_tool_has_a_description():
    """The docstring is the whole interface an agent sees."""
    for tool in await build_server().list_tools():
        assert tool.description and len(tool.description) > 40, tool.name


@pytest.mark.anyio
async def test_tools_are_callable_through_the_server(fake_grocy):
    server = build_server()
    result = await server.call_tool("list_stock", {})
    assert result is not None


def test_building_without_auth_configures_no_oauth():
    server = build_server()
    assert server.settings.auth is None


def test_stdio_is_the_default_transport():
    assert parse_args([]).transport == "stdio"


def test_auth_flags_are_mutually_exclusive():
    with pytest.raises(SystemExit):
        parse_args(["--auth", "--no-auth"])


def test_no_auth_parses_to_false():
    assert parse_args(["--transport", "http", "--no-auth"]).auth is False
    assert parse_args(["--transport", "http"]).auth is None


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_extra_tool_modules_are_registered(monkeypatch, tmp_path):
    """GROCY_MCP_EXTRA_TOOLS adds a deployment's own tools and instructions."""
    (tmp_path / "house_extras.py").write_text(
        'INSTRUCTIONS = "House extras: a test."\n'
        "def register(mcp):\n"
        "    @mcp.tool()\n"
        "    def house_tool() -> str:\n"
        '        """A tool the deployment adds, with a description long enough."""\n'
        '        return "ok"\n'
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv("GROCY_MCP_EXTRA_TOOLS", "house_extras")
    server = build_server()
    names = {t.name for t in await server.list_tools()}
    assert names == EXPECTED_TOOLS | {"house_tool"}
    assert "House extras: a test." in server.instructions


def test_a_missing_extra_module_stops_the_server(monkeypatch):
    monkeypatch.setenv("GROCY_MCP_EXTRA_TOOLS", "no_such_module_here")
    with pytest.raises(ModuleNotFoundError):
        build_server()


@pytest.mark.anyio
async def test_a_tools_error_message_reaches_the_model():
    """mcp 2.x hides any exception but ToolError; ours pass their message on."""
    from mcp.client import Client

    server = build_server()

    @server.tool()
    def picky(name: str) -> str:
        """A tool that refuses, with a message written for the model to act on."""
        raise ValueError(f"No product matches {name!r}. Call search_products first.")

    async with Client(server) as client:
        result = await client.call_tool("picky", {"name": "milk"})
    assert result.is_error
    assert "No product matches 'milk'. Call search_products first." in result.content[0].text
