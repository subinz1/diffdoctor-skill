#!/usr/bin/env python3
"""
AI-Guard Model Context Protocol (MCP) Server
Exposes TokenLock, DiffDoctor, and CodeScout tools directly to AI coding agents over stdio.
"""

import os
import sys
import json
import subprocess

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WORKSPACES_ROOT = os.path.dirname(os.path.dirname(SCRIPT_DIR))

TOKENLOCK_PY = os.path.join(WORKSPACES_ROOT, 'tokenlock-skill', 'scripts', 'tokenlock.py')
DIFFDOCTOR_PY = os.path.join(WORKSPACES_ROOT, 'diffdoctor-skill', 'scripts', 'diffdoctor.py')
CODESCOUT_PY = os.path.join(WORKSPACES_ROOT, 'codescout-skill', 'scripts', 'codescout.py')
AI_GUARD_PY = os.path.join(WORKSPACES_ROOT, 'diffdoctor-skill', 'scripts', 'ai_guard.py')

TOOLS = [
    {
        "name": "ai_guard_audit",
        "description": "Performs a 360° repository health check running TokenLock, DiffDoctor, and CodeScout. Returns an overall quality score (0-100%) and breakdown.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Target repository or directory path (default: .)"}
            }
        }
    },
    {
        "name": "tokenlock_audit",
        "description": "Audits UI code for design system token drift, arbitrary brackets (e.g. p-[14px]), and hardcoded hex values.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory or file to audit (default: .)"},
                "fix": {"type": "boolean", "description": "Automatically rewrite arbitrary brackets with nearest standard tokens"}
            }
        }
    },
    {
        "name": "diffdoctor_triage",
        "description": "Audits git diffs for the 6 classic AI traps: Test Theater, Swallowed Exceptions, Debug Debris, Secret Leaks, Mock Data in Prod, and Scope Creep.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {"type": "string", "description": "Base branch or patch file path (default: git diff HEAD)"},
                "strict": {"type": "boolean", "description": "Fail on warnings as well as critical traps"}
            }
        }
    },
    {
        "name": "codescout_search",
        "description": "Searches codebase index for existing functions and utilities to prevent reinventing the wheel. Returns import snippets and similarity scores.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Function name, concept, or keyword (e.g. 'formatDate', 'currency')"},
                "path": {"type": "string", "description": "Directory to search (default: .)"}
            },
            "required": ["query"]
        }
    },
    {
        "name": "codescout_duplicates",
        "description": "Scans the codebase for duplicate function names and copy-pasted utility declarations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Directory to audit for duplicates (default: .)"}
            }
        }
    }
]

def handle_call_tool(tool_name: str, arguments: dict):
    if tool_name == "ai_guard_audit":
        path = arguments.get("path", ".")
        res = subprocess.run([sys.executable, AI_GUARD_PY, "audit", path, "--json"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return {"content": [{"type": "text", "text": res.stdout or res.stderr}]}

    elif tool_name == "tokenlock_audit":
        path = arguments.get("path", ".")
        fix = arguments.get("fix", False)
        cmd = [sys.executable, TOKENLOCK_PY, path, "--json"]
        if fix:
            cmd.append("--fix")
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return {"content": [{"type": "text", "text": res.stdout or res.stderr}]}

    elif tool_name == "diffdoctor_triage":
        target = arguments.get("target")
        strict = arguments.get("strict", False)
        cmd = [sys.executable, DIFFDOCTOR_PY, "--json"]
        if target:
            cmd.extend(["--base", target])
        if strict:
            cmd.append("--strict")
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return {"content": [{"type": "text", "text": res.stdout or res.stderr}]}

    elif tool_name == "codescout_search":
        query = arguments.get("query", "")
        path = arguments.get("path", ".")
        res = subprocess.run([sys.executable, CODESCOUT_PY, query, path, "--json"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return {"content": [{"type": "text", "text": res.stdout or res.stderr}]}

    elif tool_name == "codescout_duplicates":
        path = arguments.get("path", ".")
        res = subprocess.run([sys.executable, CODESCOUT_PY, "--dir", path, "--audit", "--json"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return {"content": [{"type": "text", "text": res.stdout or res.stderr}]}

    return {"isError": True, "content": [{"type": "text", "text": f"Unknown tool: {tool_name}"}]}

def run_mcp_server():
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue

        req_id = req.get("id")
        method = req.get("method")

        if method == "initialize":
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "ai-guard-skills", "version": "1.0.0"}
                }
            }
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()

        elif method == "tools/list":
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"tools": TOOLS}
            }
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()

        elif method == "tools/call":
            params = req.get("params", {})
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            result = handle_call_tool(tool_name, arguments)
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": result
            }
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()

if __name__ == '__main__':
    run_mcp_server()

