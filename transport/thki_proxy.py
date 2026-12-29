import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import requests

HOST = "127.0.0.1"
PORT = 8765
UPSTREAM = "https://" + os.environ["AMC_PROVIDER_HOST"] + "/api/v1/chat/completions"


class ProxyHandler(BaseHTTPRequestHandler):

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404, "Endpoint not found")
            return

        api_key = os.environ.get("THKI_API_KEY")
        if not api_key:
            self.send_error(500, "THKI_API_KEY is not configured")
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 10_000_000:
                self.send_error(400, "Invalid request size")
                return

            payload = json.loads(self.rfile.read(length))

            if not isinstance(payload, dict):
                self.send_error(400, "Expected JSON object")
                return

            # Remove parameters unsupported by KI:connect.
            payload.pop("store", None)

            # GPT 5.5 expects max_completion_tokens.
            if "max_tokens" in payload:
                value = payload.pop("max_tokens")
                payload.setdefault("max_completion_tokens", value)

            streaming = payload.get("stream", False)

            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }

            with requests.post(
                UPSTREAM,
                json=payload,
                headers=headers,
                stream=streaming,
                timeout=(15, 180),
            ) as response:

                self.send_response(response.status_code)

                content_type = response.headers.get(
                    "Content-Type", "application/json"
                )
                self.send_header("Content-Type", content_type)
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()

                if streaming:
                    for chunk in response.iter_content(chunk_size=4096):
                        if chunk:
                            self.wfile.write(chunk)
                            self.wfile.flush()
                else:
                    self.wfile.write(response.content)

        except (BrokenPipeError, ConnectionResetError):
            pass
        except requests.RequestException:
            self.send_error(502, "Upstream request failed")
        except (ValueError, json.JSONDecodeError):
            self.send_error(400, "Invalid JSON request")

    def log_message(self, format, *args):
        # Avoid logging prompts, tokens, or API credentials.
        pass


if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), ProxyHandler)

    print(f"THKI Proxy listening on http://{HOST}:{PORT}", flush=True)
    print("Upstream: KI:connect Chat Completions", flush=True)
    print("Press Ctrl+C to stop.", flush=True)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nProxy stopped.")
    finally:
        server.server_close()
