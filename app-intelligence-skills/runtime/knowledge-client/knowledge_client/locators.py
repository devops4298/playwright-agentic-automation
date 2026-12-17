"""Deterministic locator recipe generation and rendering to Playwright selector strings.

The rendered string is passed as `target` to Playwright MCP action tools (verified to accept
selectors). Recipes are the durable knowledge; selector strings are derived on demand.
"""
from __future__ import annotations

from typing import Any


def _q(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _scope_item(s: dict[str, Any]) -> str:
    if s.get("test_id"):
        return f'internal:testid=[data-testid="{_q(s["test_id"])}"s]'
    out = f"internal:role={s['role']}"
    if s.get("name"):
        out += f'[name="{_q(s["name"])}"s]'
    return out


def render_selector(recipe: dict[str, Any]) -> str:
    """Render a locator recipe to a Playwright selector string (exact, case-sensitive)."""
    if "ref" in recipe:
        raise ValueError("recipes must never contain snapshot refs")
    parts = [_scope_item(s) for s in recipe.get("scope", [])]
    if recipe.get("test_id"):
        leaf = f'internal:testid=[data-testid="{_q(recipe["test_id"])}"s]'
    elif recipe.get("role"):
        leaf = f"internal:role={recipe['role']}"
        if recipe.get("name") is not None:
            mode = recipe.get("name_match", "exact")
            if mode == "exact":
                leaf += f'[name="{_q(recipe["name"])}"s]'
            elif mode == "substring":
                leaf += f'[name="{_q(recipe["name"])}"i]'
            else:
                raise ValueError("regex name_match is not renderable as a selector string")
    elif recipe.get("label"):
        leaf = f'internal:label="{_q(recipe["label"])}"s'
    elif recipe.get("placeholder"):
        leaf = f'internal:attr=[placeholder="{_q(recipe["placeholder"])}"s]'
    elif recipe.get("text"):
        leaf = f'internal:text="{_q(recipe["text"])}"s'
    elif recipe.get("css"):
        leaf = f"css={recipe['css']}"
    elif recipe.get("xpath"):
        leaf = f"xpath={recipe['xpath']}"
    else:
        raise ValueError("recipe has no usable strategy")
    parts.append(leaf)
    sel = " >> ".join(parts)
    if recipe.get("nth") is not None:
        sel += f" >> nth={recipe['nth']}"
    return sel


def recipe_for(role: str, name: str, scope: list[dict[str, str]] | None = None) -> tuple[str, dict[str, Any]]:
    """Return (strategy, recipe) for a role+name element, optionally scoped."""
    recipe: dict[str, Any] = {"role": role, "name": name, "name_match": "exact"}
    if scope:
        recipe["scope"] = scope
        return "scoped-chain", recipe
    return "role-name", recipe
