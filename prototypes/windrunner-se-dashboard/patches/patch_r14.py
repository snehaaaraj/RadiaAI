"""rev14: point the page at the installed VioletGov connector.

The org's connector is registered as "Violetgov MCP" (custom connector, mcp.violetgov.com,
tools exposed as mcp__Violetgov_MCP__*). The page called and declared server "VioletGov",
so claude.ai showed "This artifact needs a connector: VioletGov, Not set up yet" and every
Violet call failed with server_not_connected. The tool name (exploreEntities) and its
argument/payload shape were confirmed against the live connector on 2026-12-15; only the
server name changes. The artifact declaration is changed separately (declare_capabilities).

Usage: python3 patch_r14.py <rev13 index.html> <rev14 index.html>
"""
import sys

src, dst = sys.argv[1], sys.argv[2]
h = open(src, encoding='utf-8').read()
NAME = 'Violetgov MCP'

def rep(old, new):
    global h
    n = h.count(old)
    assert n == 1, f'anchor occurs {n} times: {old[:80]!r}'
    h = h.replace(old, new)

# server name used by every callTool
rep("const SERVER = 'VioletGov';", f"const SERVER = '{NAME}'; /* claude.ai connector display name; must match the artifact's mcp declaration */")
# user-facing text naming the connector
rep('through your VioletGov connector (2 calls)', f'through your {NAME} connector (2 calls)')
rep('with the VioletGov connector. The snapshot is still shown.', f'with the {NAME} connector. The snapshot is still shown.')
rep("needs_reauth: 'Reconnect VioletGov in claude.ai", f"needs_reauth: 'Reconnect {NAME} in claude.ai")
rep("server_not_connected: 'Add the VioletGov connector in claude.ai", f"server_not_connected: 'Add the {NAME} connector in claude.ai")
rep("selection_required: 'Choose which VioletGov connector", f"selection_required: 'Choose which {NAME} connector")
rep("This page is not allowed to use VioletGov for you.", f"This page is not allowed to use {NAME} for you.")
# button was renamed "Retrieve Current Data" earlier; the approval hint still named the old label
rep("press Check Violet now again and allow it", "press Retrieve Current Data again and allow it")
rep('with the Atlassian and VioletGov connectors. The snapshot is still shown.', f'with the Atlassian and {NAME} connectors. The snapshot is still shown.')
# code comments
rep('/* ---------- live check (VioletGov) ---------- */', f'/* ---------- live check ({NAME}) ---------- */')
rep("/* ---------- pull latest data (Atlassian + VioletGov through the viewer's connectors) ---------- */", f"/* ---------- pull latest data (Atlassian + {NAME} through the viewer's connectors) ---------- */")

assert 'VioletGov' not in h, 'VioletGov still present'
open(dst, 'w', encoding='utf-8').write(h)
print('ok', len(h))
