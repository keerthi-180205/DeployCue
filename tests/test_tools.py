import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from pydantic import BaseModel

from deploycue.tools import CheckUrl, ReadContainerLogs, Tier, Tool, ToolRegistry, ToolResult

# ----------------------------------------------------------------------- base behaviour


class EchoInput(BaseModel):
    text: str


class Echo(Tool):
    name = "echo"
    description = "Echo text back."
    tier = Tier.READ_ONLY
    input_model = EchoInput

    def run(self, params: EchoInput) -> ToolResult:
        return ToolResult(ok=True, data={"text": params.text})


class Crasher(Echo):
    name = "crasher"

    def run(self, params: EchoInput) -> ToolResult:
        raise RuntimeError("secret internal detail")


def test_schema_describes_the_tool_to_the_model():
    schema = Echo().schema()
    assert schema["name"] == "echo"
    assert schema["description"] == "Echo text back."
    assert "text" in schema["input_schema"]["properties"]


def test_invalid_input_becomes_an_error_result_not_an_exception():
    result = Echo().execute({"wrong": 1})
    assert not result.ok
    assert "invalid input" in result.error


def test_tool_crash_is_contained_and_does_not_leak_details():
    result = Crasher().execute({"text": "hi"})
    assert not result.ok
    assert "RuntimeError" in result.error
    assert "secret internal detail" not in result.error


def test_registry_rejects_duplicate_names():
    registry = ToolRegistry([Echo()])
    with pytest.raises(ValueError):
        registry.register(Echo())


# ---------------------------------------------------------------------------- check_url


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path == "/boom":
            self.send_response(500)
            body = b"server error"
        elif self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "http://169.254.169.254/latest/meta-data/")
            body = b""
        else:
            self.send_response(200)
            body = b"hello from the app"
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def test_check_url_reports_status_and_body(server):
    result = CheckUrl(allow_private=True).execute({"url": server + "/"})
    assert result.ok
    assert result.data["status"] == 200
    assert result.data["body_preview"] == "hello from the app"


def test_check_url_reports_error_status_as_a_successful_check(server):
    result = CheckUrl(allow_private=True).execute({"url": server + "/boom"})
    assert result.ok
    assert result.data["status"] == 500


def test_check_url_does_not_follow_redirects(server):
    result = CheckUrl(allow_private=True).execute({"url": server + "/redirect"})
    assert result.ok
    assert result.data["status"] == 302


def test_check_url_blocks_private_addresses_by_default(server):
    result = CheckUrl().execute({"url": server + "/"})
    assert not result.ok
    assert "blocked" in result.error


def test_check_url_blocks_cloud_metadata_address():
    result = CheckUrl().execute({"url": "http://169.254.169.254/latest/meta-data/"})
    assert not result.ok
    assert "blocked" in result.error


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://example.com", "not a url"])
def test_check_url_rejects_non_http_urls(url):
    result = CheckUrl().execute({"url": url})
    assert not result.ok
    assert "invalid input" in result.error


# ------------------------------------------------------------------ read_container_logs


def test_read_logs_runs_a_fixed_argument_list(monkeypatch):
    calls = []

    def fake_run(argv, **kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, stdout="line1\n", stderr="line2\n")

    monkeypatch.setattr(subprocess, "run", fake_run)
    result = ReadContainerLogs().execute({"container": "web-1", "tail": 20})

    assert result.ok
    assert calls == [["docker", "logs", "--tail", "20", "web-1"]]
    assert "line1" in result.data["logs"] and "line2" in result.data["logs"]


@pytest.mark.parametrize("name", ["--privileged", "web; rm -rf /", "$(whoami)", "", "a b"])
def test_read_logs_rejects_dangerous_container_names(name, monkeypatch):
    def must_not_run(*args, **kwargs):
        raise AssertionError("docker must not be called with an invalid name")

    monkeypatch.setattr(subprocess, "run", must_not_run)
    result = ReadContainerLogs().execute({"container": name})
    assert not result.ok
    assert "invalid input" in result.error


def test_read_logs_reports_docker_errors(monkeypatch):
    def fake_run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 1, stdout="", stderr="No such container: web-1")

    monkeypatch.setattr(subprocess, "run", fake_run)
    result = ReadContainerLogs().execute({"container": "web-1"})
    assert not result.ok
    assert "No such container" in result.error


def test_read_logs_truncates_huge_output(monkeypatch):
    def fake_run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 0, stdout="x" * 20000, stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    result = ReadContainerLogs().execute({"container": "web-1"})
    assert result.ok
    assert result.data["truncated"] is True
    assert len(result.data["logs"]) == 8000
