"""Run inside a started standalone container: when the LLM services lost their
configuration, every request and token still goes to the address the deployment
sets by environment, and to no LLM provider.

    podman exec -i CONTAINER sh -c 'cat > /tmp/check.py && PYTHONPATH=/octobot python /tmp/check.py' \\
        < check_llm_address.py

Each case runs both LLM services in a new process with a local gateway. Any
other address is refused and recorded. A control case without the address
variables must be caught, otherwise the check itself is blind.
"""
import http.server
import json
import os
import socket
import subprocess
import sys
import threading

TOKEN = "gateway-token"
MODEL = "gateway-model"
ADDRESS_VARIABLES = ("LLM_CUSTOM_BASE_URL", "OPENAI_BASE_URL", "OPENAI_API_BASE")
LOST_CONFIGURATIONS = {
    "no configuration": {},
    "no services": {"services": {}},
    "empty services": {"services": {"GPT": {}, "langchain": {}}},
    "blank values": {
        "services": {
            "GPT": {"llm-custom-base-url": "", "model": "", "api-key": ""},
            "langchain": {"base-url": "", "model": "", "api-key": ""},
        }
    },
}


class Gateway(http.server.BaseHTTPRequestHandler):
    requests: list[dict] = []

    def _answer(self, content: dict) -> None:
        body = json.dumps(content).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _record(self, model=None) -> None:
        self.requests.append(
            {"path": self.path, "authorization": self.headers.get("Authorization"), "model": model}
        )

    def do_GET(self) -> None:
        self._record()
        self._answer({"object": "list", "data": [{"id": MODEL, "object": "model", "created": 0, "owned_by": "test"}]})

    def do_POST(self) -> None:
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self._record(request.get("model"))
        self._answer({
            "id": "1", "object": "chat.completion", "created": 0, "model": request.get("model"),
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "ok"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        })

    def log_message(self, *_) -> None:
        pass


def use_services(configuration: dict) -> list[str]:
    """Start both services and ask each for a completion. Returns the refused hosts."""
    import asyncio

    refused = []
    resolve = socket.getaddrinfo

    def local_only(host, *args, **kwargs):
        name = host.decode() if isinstance(host, bytes) else host
        if name not in ("127.0.0.1", "localhost"):
            refused.append(name)
            raise socket.gaierror(f"{name} is not the gateway")
        return resolve(host, *args, **kwargs)

    socket.getaddrinfo = local_only
    import octobot_commons.logging as logging
    from tentacles.Services.Services_bases.gpt_service.gpt import LLMService
    from tentacles.Services.Services_bases.langchain_service.langchain import LangChainService

    async def ask() -> None:
        for service_class in (LLMService, LangChainService):
            service = service_class()
            service.logger = logging.get_logger(service_class.__name__)
            service.config = json.loads(json.dumps(configuration))
            await service.prepare()
            try:
                answer = await service.get_completion([service.create_message("user", "hello")], max_tokens=10)
                print(service_class.__name__, "answer:", answer, file=sys.stderr)
            except Exception as error:  # the refused address: recorded above
                print(service_class.__name__, type(error).__name__, file=sys.stderr)

    asyncio.run(ask())
    return refused


def run_case(configuration: dict, port: int, with_address: bool) -> tuple[list[str], list[dict]]:
    Gateway.requests.clear()
    environment = {
        name: value for name, value in os.environ.items()
        if not any(part in name.upper() for part in ("LLM", "OPENAI", "LANGCHAIN", "LANGSMITH", "NVIDIA", "GPT", "PROXY"))
    }
    environment.update(
        OPENAI_SECRET_KEY=TOKEN, LANGCHAIN_API_KEY=TOKEN, LLM_MODEL=MODEL, LANGCHAIN_MODEL=MODEL,
        LLM_ADDRESS_CASE=json.dumps(configuration),
    )
    if with_address:
        environment.update({name: f"http://127.0.0.1:{port}/v1" for name in ADDRESS_VARIABLES})
    process = subprocess.run(
        [sys.executable, __file__], env=environment, capture_output=True, text=True, timeout=300, check=False
    )
    lines = [line for line in process.stdout.splitlines() if line.startswith("REFUSED ")]
    assert len(lines) == 1, f"case did not finish: {process.stderr[-2000:]}"
    return json.loads(lines[0].removeprefix("REFUSED ")), list(Gateway.requests)


def main() -> None:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    for name, configuration in LOST_CONFIGURATIONS.items():
        refused, requests = run_case(configuration, port, with_address=True)
        completions = [request for request in requests if request["path"] == "/v1/chat/completions"]
        assert not refused, f"{name}: requests left for {sorted(set(refused))}"
        assert len(completions) >= 2, f"{name}: {len(completions)} completions reached the gateway"
        assert {request["model"] for request in completions} == {MODEL}, f"{name}: {completions}"
        assert {request["authorization"] for request in requests} == {f"Bearer {TOKEN}"}, f"{name}: wrong token"
        print(f"{name}: {len(requests)} requests, all to the gateway")
    refused, requests = run_case({}, port, with_address=False)
    assert refused and not requests, "control: without an address the check should see a provider"
    print(f"control without the address variables is caught: {sorted(set(refused))}")


if "LLM_ADDRESS_CASE" in os.environ:
    print("REFUSED " + json.dumps(use_services(json.loads(os.environ["LLM_ADDRESS_CASE"]))))
else:
    main()
