#!/usr/bin/env python3
"""
Fetches a VLESS subscription URL (or uses a direct URI),
parses the VLESS link, and generates an Xray-core JSON config.
"""

import sys
import json
import base64
import ssl
import urllib.request
import urllib.parse


def fetch_subscription(url):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(url, headers={"User-Agent": "XrayClient/1.0"})
    with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
        return resp.read().decode("utf-8").strip()


def decode_subscription(data):
    """Try base64 decode; fall back to plain text."""
    try:
        decoded = base64.b64decode(data).decode("utf-8").strip()
        return decoded.splitlines()
    except Exception:
        return data.splitlines()


def parse_vless_uri(uri):
    uri = uri.strip()
    if not uri.startswith("vless://"):
        raise ValueError(f"Not a VLESS URI: {uri[:30]}...")

    rest = uri[len("vless://"):]

    # Fragment (server name / label)
    name = ""
    if "#" in rest:
        rest, name = rest.rsplit("#", 1)
        name = urllib.parse.unquote(name)

    # Query string
    params = {}
    if "?" in rest:
        user_server, qs = rest.split("?", 1)
        params = dict(urllib.parse.parse_qsl(qs))
    else:
        user_server = qs = ""

    # UUID @ host:port
    uuid, server_port = user_server.split("@", 1)
    if ":" in server_port:
        address, port_str = server_port.rsplit(":", 1)
        port = int(port_str)
    else:
        address = server_port
        port = 443

    return {
        "uuid": uuid,
        "address": address,
        "port": port,
        "params": params,
        "name": name,
    }


def build_xray_config(parsed, socks_port, log_level="warning"):
    p = parsed["params"]

    encryption = p.get("encryption", "none")
    network = p.get("type", "tcp")
    security = p.get("security", "none")

    # --- stream settings ---
    stream = {"network": network}

    # transport
    if network == "xhttp":
        s = {}
        if "path" in p:
            s["path"] = p["path"]
        if "host" in p:
            s["host"] = p["host"]
        if "mode" in p:
            s["mode"] = p["mode"]
        if s:
            stream["xhttpSettings"] = s

    elif network == "ws":
        s = {}
        if "path" in p:
            s["path"] = p["path"]
        if "host" in p:
            s["headers"] = {"Host": p["host"]}
        if s:
            stream["wsSettings"] = s

    elif network == "grpc":
        s = {}
        if "serviceName" in p:
            s["serviceName"] = p["serviceName"]
        if "mode" in p:
            s["mode"] = p["mode"]
        if s:
            stream["grpcSettings"] = s

    elif network in ("tcp", "raw"):
        if p.get("headerType") == "http":
            s = {
                "header": {
                    "type": "http",
                    "request": {"path": [p.get("path", "/")]},
                }
            }
            if "host" in p:
                s["header"]["request"]["headers"] = {"Host": [p["host"]]}
            stream["tcpSettings"] = s

    elif network == "kcp":
        s = {}
        if "headerType" in p:
            s["header"] = {"type": p["headerType"]}
        if "seed" in p:
            s["seed"] = p["seed"]
        if s:
            stream["kcpSettings"] = s

    # security
    if security == "reality":
        r = {}
        if "sni" in p:
            r["serverName"] = p["sni"]
        if "fp" in p:
            r["fingerprint"] = p["fp"]
        if "pbk" in p:
            r["publicKey"] = p["pbk"]
        if "sid" in p:
            r["shortId"] = p["sid"]
        if "spx" in p:
            r["spiderX"] = p["spx"]
        stream["security"] = "reality"
        stream["realitySettings"] = r

    elif security == "tls":
        t = {}
        if "sni" in p:
            t["serverName"] = p["sni"]
        if "fp" in p:
            t["fingerprint"] = p["fp"]
        if "alpn" in p:
            t["alpn"] = p["alpn"].split(",")
        stream["security"] = "tls"
        stream["tlsSettings"] = t

    # --- user ---
    user = {
        "id": parsed["uuid"],
        "encryption": encryption,
    }
    flow = p.get("flow", "")
    if flow:
        user["flow"] = flow

    # --- full config ---
    config = {
        "log": {"loglevel": log_level},
        "inbounds": [
            {
                "listen": "0.0.0.0",
                "port": socks_port,
                "protocol": "socks",
                "settings": {"auth": "noauth", "udp": True},
                "tag": "socks-in",
            }
        ],
        "outbounds": [
            {
                "protocol": "vless",
                "settings": {
                    "vnext": [
                        {
                            "address": parsed["address"],
                            "port": parsed["port"],
                            "users": [user],
                        }
                    ]
                },
                "streamSettings": stream,
                "tag": "proxy",
            },
            {"protocol": "freedom", "tag": "direct"},
        ],
    }
    return config


def main():
    if len(sys.argv) < 3:
        print(
            "Usage: parse_sub.py <SUB_URL|-> <SOCKS_PORT> [SERVER_INDEX] [LOG_LEVEL] [VLESS_URI]",
            file=sys.stderr,
        )
        sys.exit(1)

    sub_url = sys.argv[1]
    socks_port = int(sys.argv[2])
    server_index = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    log_level = sys.argv[4] if len(sys.argv) > 4 else "warning"
    direct_uri = sys.argv[5] if len(sys.argv) > 5 else ""

    # Get VLESS URI(s)
    if direct_uri:
        vless_uris = [direct_uri]
    elif sub_url and sub_url != "-":
        raw = fetch_subscription(sub_url)
        lines = decode_subscription(raw)
        vless_uris = [u.strip() for u in lines if u.strip().startswith("vless://")]
    else:
        print("ERROR: provide SUB_URL or VLESS_URI", file=sys.stderr)
        sys.exit(1)

    if not vless_uris:
        print("ERROR: no VLESS URIs found", file=sys.stderr)
        sys.exit(1)

    if server_index >= len(vless_uris):
        print(
            f"ERROR: SERVER_INDEX={server_index} out of range "
            f"(found {len(vless_uris)} server(s))",
            file=sys.stderr,
        )
        sys.exit(1)

    parsed = parse_vless_uri(vless_uris[server_index])
    config = build_xray_config(parsed, socks_port, log_level)

    # Config to stdout
    print(json.dumps(config, indent=2))

    # Info to stderr
    print(
        f"Server: {parsed['name']} -> {parsed['address']}:{parsed['port']}",
        file=sys.stderr,
    )
    print(
        f"Transport: {parsed['params'].get('type','tcp')} | "
        f"Security: {parsed['params'].get('security','none')}",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
