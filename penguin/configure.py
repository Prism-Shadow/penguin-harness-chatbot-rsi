"""Register or read back configuration only. This module has no Session or Task operations."""
import argparse
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Client:
    def __init__(self, address, token_file):
        origin = urlsplit(address)
        if (origin.scheme != "http" or origin.hostname not in ("localhost", "127.0.0.1", "::1")
                or origin.username or origin.password or origin.path not in ("", "/")
                or origin.query or origin.fragment or origin.port is None):
            raise ValueError("Select an explicit HTTP loopback origin and port")
        self.address = address.rstrip("/")
        self.token = token_file.read_text(encoding="utf-8").strip()
        if not self.token or "\n" in self.token or "\r" in self.token:
            raise ValueError("Expected one local server token")
        self.http = build_opener(ProxyHandler({}), NoRedirect())

    def call(self, method, path, body=None):
        payload = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
        attempts = 3 if method == "GET" else 1
        for attempt in range(attempts):
            request = Request(self.address + path, data=payload, method=method,
                              headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
            try:
                with self.http.open(request, timeout=25) as response:
                    return json.load(response)
            except HTTPError as error:
                raise SystemExit(f"PenguinHarness {method} {path} returned HTTP {error.code}") from None
            except TimeoutError:
                if attempt + 1 >= attempts:
                    raise


def configure(client, spec, workspace, apply):
    project = spec["project_id"]
    available = client.call("GET", "/api/projects")["projects"]
    if not any(row["projectId"] == project for row in available):
        if not apply:
            raise SystemExit(f"Project is not registered: {project}")
        client.call("POST", "/api/projects", {"projectId": project, "name": spec["name"]})

    root = "/api/projects/" + project
    agents_path = root + "/agents"
    initial = {row["agentId"] for row in client.call("GET", agents_path)["agents"]}
    for lane in spec["agents"]:
        agent = lane["id"]
        if agent not in initial:
            if not apply:
                raise SystemExit(f"Agent is not registered: {agent}")
            client.call("POST", agents_path, {"agentId": agent, "name": lane["name"],
                                             "defaultPlugins": False, "plugins": []})
        route = f"{agents_path}/{agent}/config"
        actual = client.call("GET", route)
        if apply and (actual["config"]["maxTurns"] != lane["max_turns"]
                      or actual["agentsMd"].strip() != lane["instructions"]):
            client.call("PUT", route, {"config": {"maxTurns": lane["max_turns"]}, "agentsMd": lane["instructions"]})
            actual = client.call("GET", route)
        if (actual["config"]["maxTurns"] != lane["max_turns"]
                or actual["agentsMd"].strip() != lane["instructions"]):
            raise SystemExit(f"Agent instructions or request cap differ: {agent}")

    route = root + "/chat-defaults"
    expected = {"workspace": str(workspace), "agentId": spec["default_agent"],
                "approvalMode": "deny-all", "thinkingLevel": "low"}
    actual = client.call("GET", route)
    if apply and any(actual.get(k) != v for k, v in expected.items()):
        client.call("PUT", route, expected)
        actual = client.call("GET", route)
    if any(actual.get(k) != v for k, v in expected.items()):
        raise SystemExit("Project new-chat defaults differ")

    catalog = client.call("GET", root + "/models")["models"]
    registered = client.call("GET", agents_path)["agents"]
    agents = []
    for lane in spec["agents"]:
        model = next((row for row in catalog if row["provider"] == lane["provider"]
                      and row["modelId"] == lane["model_id"]), None)
        live = next(row for row in registered if row["agentId"] == lane["id"])
        agents.append({"id": lane["id"], "instructions_verified": True, "max_turns": lane["max_turns"],
                       "model": lane["provider"] + "/" + lane["model_id"], "model_listed": model is not None,
                       "credential_configured": bool(model and model["effective"].get("apiKeyMasked")),
                       "sessions": live["sessionCount"], "active_sessions": live["activeSessionCount"]})
    return {"project": project, "workspace_exists": workspace.is_dir(), "workspace": str(workspace),
            "new_chat_approval": actual["approvalMode"], "agents": agents}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("development", "evaluation"))
    parser.add_argument("--server", required=True)
    parser.add_argument("--token-file", required=True, type=Path)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--apply", action="store_true", help="Register or update the selected experiment project.")
    args = parser.parse_args()
    workspace = args.workspace
    if not workspace.is_absolute() or not workspace.is_dir():
        parser.error("--workspace must be an existing absolute path on the server host")
    spec = json.loads(Path(__file__).with_name("projects.json").read_text(encoding="utf-8"))[args.role]
    result = configure(Client(args.server, args.token_file), spec, workspace, args.apply)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
