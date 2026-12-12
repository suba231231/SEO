import gzip
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any


TARGET_PAGES: dict[str, tuple[int, str, dict[str, str]]] = {
    "/": (
        200,
        """<!doctype html><html><head>
        <title>Acme Cloud Security Platform - Home</title>
        <meta name="description" content="Acme helps engineering teams automate cloud security posture and compliance monitoring."/>
        <link rel="canonical" href="/"/>
        <script type="application/ld+json">{"@context":"https://schema.org","@type":"Organization","name":"Acme Security"}</script>
        </head><body>
        <h1>Cloud Security Posture Management</h1>
        <p>Automate compliance checks, container scanning, and vulnerability prioritization across your cloud infrastructure.</p>
        <a href="/features">Features</a>
        <a href="/pricing">Pricing</a>
        <a href="/blog/thin-post">Thin Post</a>
        <a href="/broken-link">Broken Page</a>
        <a href="/blocked-by-robots">Blocked Page</a>
        <a href="/redirect-one">Redirect Chain</a>
        <a href="/calendar/2026/01/01/page/101">Calendar Trap</a>
        <a href="https://external.example.org/docs" rel="noopener">External Docs</a>
        <img src="/logo.png" alt="Acme Logo"/>
        <img src="/hero.png"/>
        </body></html>""",
        {"Content-Type": "text/html; charset=utf-8"},
    ),
    "/features": (
        200,
        """<!doctype html><html><head>
        <title>Features | Acme Cloud Security</title>
        <meta name="description" content="Explore cloud posture scanning, IAM least privilege analysis, and runtime alerts."/>
        </head><body>
        <h1>Platform Features</h1>
        <h3>Skipped Heading Level</h3>
        <p>Continuous cloud security posture monitoring detects misconfigurations in storage buckets, IAM roles, and Kubernetes clusters before attackers exploit them.</p>
        <a href="/">Home</a> <a href="/cloud-compliance-guide">Cloud Compliance Guide</a>
        </body></html>""",
        {"Content-Type": "text/html; charset=utf-8"},
    ),
    "/pricing": (
        200,
        """<!doctype html><html><head>
        <title>Pricing</title>
        </head><body>
        <h1>Simple Transparent Pricing</h1>
        <h1>Second H1 Issue</h1>
        <p>Start free with up to 50 cloud resources, or upgrade to Pro for unlimited automated compliance reports and team RBAC.</p>
        <a href="/">Home</a> <a href="/cloud-compliance-guide">Cloud Compliance Guide</a>
        </body></html>""",
        {"Content-Type": "text/html; charset=utf-8"},
    ),
    "/blog/thin-post": (
        200,
        """<!doctype html><html><head>
        <title>Quick Update</title>
        <meta name="robots" content="noindex, follow"/>
        </head><body>
        <p>Short announcement post with very few words.</p>
        </body></html>""",
        {"Content-Type": "text/html; charset=utf-8"},
    ),
    "/orphan-page": (
        200,
        """<!doctype html><html><head>
        <title>Orphan Guide on Cloud Compliance</title>
        <meta name="description" content="Comprehensive SOC 2 and ISO 27001 cloud compliance checklist."/>
        </head><body>
        <h1>Cloud Compliance Guide</h1>
        <p>This page is listed in the sitemap but has no incoming internal links from any other page on the site.</p>
        </body></html>""",
        {"Content-Type": "text/html; charset=utf-8"},
    ),
    "/blocked-by-robots": (
        200,
        "<html><head><title>Blocked</title></head><body><h1>Should Not Be Crawled</h1></body></html>",
        {"Content-Type": "text/html; charset=utf-8"},
    ),
    "/redirect-one": (302, "", {"Location": "/redirect-two"}),
    "/redirect-two": (
        200,
        "<html><head><title>Redirect Destination</title></head><body><h1>Arrived</h1><p>Final destination after redirect.</p></body></html>",
        {"Content-Type": "text/html; charset=utf-8"},
    ),
    "/broken-link": (
        404,
        "<html><head><title>Not Found</title></head><body><h1>404</h1></body></html>",
        {"Content-Type": "text/html; charset=utf-8"},
    ),
    "/redirect-to-metadata": (
        302,
        "",
        {"Location": "http://169.254.169.254/latest/meta-data/"},
    ),
}


def make_handler(routes: dict[str, tuple[int, str, dict[str, str]]]):
    class FixtureHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path == "/robots.txt":
                host = self.headers.get("Host", "127.0.0.1")
                body = (
                    "User-agent: *\n"
                    "Disallow: /blocked-by-robots\n"
                    f"Sitemap: http://{host}/sitemap.xml\n"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if path == "/sitemap.xml":
                host = self.headers.get("Host", "127.0.0.1")
                body = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                    f"<url><loc>http://{host}/</loc></url>"
                    f"<url><loc>http://{host}/features</loc></url>"
                    f"<url><loc>http://{host}/orphan-page</loc></url>"
                    "</urlset>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/xml")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if path == "/oversized":
                payload = b"A" * (6 * 1024 * 1024)
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return

            if path == "/gzip-bomb":
                payload = gzip.compress(b"B" * (6 * 1024 * 1024))
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return

            if path in routes:
                status, html, extra_headers = routes[path]
                body = html.encode("utf-8")
                self.send_response(status)
                for k, v in extra_headers.items():
                    self.send_header(k, v)
                if body:
                    self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if body:
                    self.wfile.write(body)
                return

            self.send_response(404)
            self.end_headers()

    return FixtureHandler


class LocalFixtureServer:
    def __init__(self, routes: dict[str, tuple[int, str, dict[str, str]]]) -> None:
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(routes))
        self.port = self._server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> "LocalFixtureServer":
        self._thread.start()
        return self

    def __exit__(self, *args: Any) -> None:
        self._server.shutdown()
        self._server.server_close()


COMPETITOR_PAGES: dict[str, tuple[int, str, dict[str, str]]] = {
    "/": (
        200,
        """<!doctype html><html><head>
        <title>CompetitorCloud - Enterprise Cloud Security</title>
        <meta name="description" content="Enterprise cloud security guides, comparisons, and compliance automation."/>
        </head><body>
        <h1>Enterprise Cloud Security</h1>
        <p>Explore our guides on Kubernetes runtime security, cloud compliance, and CSPM tool comparisons.</p>
        <a href="/kubernetes-runtime-security-guide">Kubernetes Runtime Security Guide</a>
        <a href="/best-cspm-tools-comparison">Best CSPM Tools Comparison</a>
        <a href="/cloud-compliance-guide">Cloud Compliance Guide</a>
        </body></html>""",
        {"Content-Type": "text/html; charset=utf-8"},
    ),
    "/kubernetes-runtime-security-guide": (
        200,
        """<!doctype html><html><head>
        <title>Kubernetes Runtime Security Guide | CompetitorCloud</title>
        <meta name="description" content="Complete guide to Kubernetes runtime security, eBPF monitoring, and pod isolation."/>
        </head><body>
        <h1>Kubernetes Runtime Security Guide</h1>
        <h2>Why Runtime Threat Detection Matters</h2>
        <p>""" + ("Kubernetes runtime security monitors syscalls, container drift, and anomalous network connections using eBPF sensors across clusters. " * 25) + """</p>
        <a href="/">Home</a> <a href="/cloud-compliance-guide">Cloud Compliance Guide</a>
        </body></html>""",
        {"Content-Type": "text/html; charset=utf-8"},
    ),
    "/best-cspm-tools-comparison": (
        200,
        """<!doctype html><html><head>
        <title>Best CSPM Tools Comparison | CompetitorCloud</title>
        <meta name="description" content="Side-by-side comparison of leading cloud security posture management tools."/>
        </head><body>
        <h1>Best CSPM Tools Comparison</h1>
        <h2>Evaluation Criteria</h2>
        <p>""" + ("Comparing cloud security posture management tools across agentless scanning, IAM graph analysis, and compliance frameworks. " * 25) + """</p>
        <a href="/">Home</a> <a href="/cloud-compliance-guide">Cloud Compliance Guide</a>
        </body></html>""",
        {"Content-Type": "text/html; charset=utf-8"},
    ),
    "/cloud-compliance-guide": (
        200,
        """<!doctype html><html><head>
        <title>Cloud Compliance Guide | CompetitorCloud</title>
        <meta name="description" content="Step-by-step SOC 2, ISO 27001, and HIPAA cloud compliance guide."/>
        </head><body>
        <h1>Cloud Compliance Guide</h1>
        <h2>Automating Evidence Collection</h2>
        <p>""" + ("Automated cloud compliance continuously verifies encryption, access controls, and audit logging against SOC 2 and ISO 27001 controls. " * 25) + """</p>
        <a href="/">Home</a> <a href="/cloud-compliance-guide">Cloud Compliance Guide</a>
        </body></html>""",
        {"Content-Type": "text/html; charset=utf-8"},
    ),
}