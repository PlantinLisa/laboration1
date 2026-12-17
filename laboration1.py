import json
import re
import sys
from http.client import HTTPConnection, HTTPException
from ipaddress import IPv4Address, IPv6Address, ip_address

MAX_RESPONSE_BYTES = 16_384
SOCKET_TIMEOUT_SECONDS = 5


class LabError(Exception):
    """Report an API or network error without exposing credentials."""


def read_ip_address() -> IPv4Address | IPv6Address:
    while True:
        value = input("Server IP (e.g. 10.3.10.104): ").strip()

        try:
            address = ip_address(value)
        except ValueError:
            print("Enter a valid IPv4 or IPv6 address.")
            continue

        # A scope identifier such as %eth0 depends on a local interface.
        if isinstance(address, IPv6Address) and address.scope_id is not None:
            print("Enter the IPv6 address without a scope identifier.")
            continue

        return address


def read_port() -> int:
    while True:
        value = input("Server port (e.g. 3000): ").strip()

        # Check the format before converting the input to an integer.
        if 1 <= len(value) <= 5 and value.isascii() and value.isdecimal():
            port = int(value)
            if 1 <= port <= 65535:
                return port

        print("Enter a port number between 1 and 65535.")


def post_json(
    connection: HTTPConnection,
    path: str,
    expected_status: int,
    *,
    token: str | None = None,
    payload: dict[str, str] | None = None,
) -> dict:
    headers = {"Accept": "application/json"}
    body = None

    if token is not None:
        headers["Authorization"] = f"Bearer {token}"

    if payload is not None:
        # Encode the request body as UTF-8 JSON.
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    try:
        connection.request("POST", path, body=body, headers=headers)

        with connection.getresponse() as response:
            if response.status != expected_status:
                raise LabError(
                    f"{path}: expected HTTP {expected_status}, "
                    f"received HTTP {response.status}."
                )

            # Read one extra byte to detect responses larger than the limit.
            raw_body = response.read(MAX_RESPONSE_BYTES + 1)

    except TimeoutError:
        raise LabError(f"{path}: the request timed out.") from None
    except ConnectionRefusedError:
        raise LabError(f"{path}: connection refused. Check the IP and port.") from None
    except (OSError, HTTPException):
        raise LabError(f"{path}: HTTP request failed. Check Tailscale.") from None

    if len(raw_body) > MAX_RESPONSE_BYTES:
        raise LabError(f"{path}: the response is too large.")

    try:
        data = json.loads(raw_body)
    except (ValueError, RecursionError):
        raise LabError(f"{path}: the response is not valid JSON.") from None

    if not isinstance(data, dict):
        raise LabError(f"{path}: expected a JSON object.")

    return data


def require_text(data: dict, field: str, path: str) -> str:
    value = data.get(field)
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise LabError(f"{path}: expected a non-empty text field '{field}'.")
    return value


def fetch_flag(address: IPv4Address | IPv6Address, port: int) -> str:
    connection = HTTPConnection(str(address), port, timeout=SOCKET_TIMEOUT_SECONDS)

    try:
        # Run the documented steps immediately because the token is short-lived.
        token_response = post_json(connection, "/api/token", 201)
        token = require_text(token_response, "token", "/api/token")

        # Validate the bearer token before placing it in an HTTP header.
        if re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token) is None:
            raise LabError("/api/token: invalid bearer token format.")

        verify_response = post_json(connection, "/api/verify", 200, token=token)
        secret = require_text(verify_response, "secret", "/api/verify")

        flag_response = post_json(
            connection,
            "/api/flag",
            200,
            token=token,
            payload={"secret": secret},
        )
        return require_text(flag_response, "flag", "/api/flag")

    finally:
        # Close the connection even if one of the steps fails.
        connection.close()


def main() -> int:
    print("+----------------------------------+")
    print("| LAB 01     /     API FLAG CLIENT |")
    print("+----------------------------------+")
    print()

    try:
        address = read_ip_address()
        port = read_port()

        # Show progress before starting the time-sensitive API sequence.
        print("\n[...] Running the lab API sequence...", flush=True)
        flag = fetch_flag(address, port)
    except (KeyboardInterrupt, EOFError):
        print("\n[INFO] Program cancelled.", file=sys.stderr)
        return 1
    except LabError as error:
        print(f"\n[ERROR] {error}", file=sys.stderr)
        return 1

    # Display the result only after the full sequence succeeds.
    print("\n+----------------------------------+")
    print("| [OK] Flag received               |")
    print("+----------------------------------+")
    print(f"  {flag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
