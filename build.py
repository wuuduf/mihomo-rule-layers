#!/usr/bin/env python3
"""Split public mihomo providers into ordered, independently routable layers."""

import http.client
import ipaddress
import json
import re
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
SOURCES = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
ALLOWLIST = {
    "ClaudeCode", "AI_domain", "LocalAreaNetwork", "MergedAdOther", "GoogleFCM",
    "Apple", "Telegram", "Netflix", "ProxyMedia", "ProxyLite", "CMBlog", "ChinaDomain", "adobe",
}
if set(SOURCES) != ALLOWLIST or not all(
    re.fullmatch(r"https://raw\.githubusercontent\.com/[\w./-]+", url) for url in SOURCES.values()
):
    raise ValueError("invalid public source manifest")

DOMAIN_TYPES = {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "DOMAIN-WILDCARD", "DOMAIN-REGEX", "GEOSITE"}
IP_TYPES = {"IP-CIDR", "IP-CIDR6", "IP-ASN", "GEOIP", "IP-SUFFIX"}
PROCESS_TYPES = {
    "PROCESS-NAME", "PROCESS-PATH", "PROCESS-NAME-REGEX", "PROCESS-PATH-REGEX",
    "PROCESS-NAME-WILDCARD", "PROCESS-PATH-WILDCARD", "URL-REGEX",
}


def source_rows(name, source):
    if name == "ClaudeCode":
        try:
            data = yaml.safe_load(source)
        except yaml.YAMLError as exc:
            raise ValueError(f"{name}: malformed YAML") from exc
        if not isinstance(data, dict) or not isinstance(data.get("payload"), list):
            raise ValueError(f"{name}: expected a YAML payload list")
        return data["payload"]
    return [line for line in source.splitlines() if line.strip() and not line.lstrip().startswith("#")]


def classify(kind, payload):
    if not payload or any(ord(char) < 32 for char in payload):
        raise ValueError("empty or multiline payload")
    if kind in IP_TYPES:
        value, *options = payload.split(",")
        if not value or options not in ([], ["no-resolve"]):
            raise ValueError("invalid destination IP options")
        if kind in {"IP-CIDR", "IP-CIDR6"}:
            if "/" not in value:
                raise ValueError("expected an IP prefix")
            ipaddress.ip_network(value, strict=False)
        if kind == "IP-ASN" and not (value.isascii() and value.isdecimal() and int(value) < 2**32):
            raise ValueError("invalid ASN")
        return "ip"
    if kind in DOMAIN_TYPES or kind in PROCESS_TYPES:
        if "," in payload and not kind.endswith("-REGEX"):
            raise ValueError("unexpected extra rule fields")
        return "domain" if kind in DOMAIN_TYPES else "process"
    raise ValueError(f"unsupported rule type {kind!r}")


def split_source(name: str, source: str) -> dict[str, str]:
    if name not in SOURCES:
        raise ValueError(f"unknown source {name!r}")
    layers = {"domain": []}
    if name != "adobe":
        layers["ip"] = []
    if name == "ProxyMedia":
        layers["process"] = []

    for index, row in enumerate(source_rows(name, source), 1):
        if not isinstance(row, str):
            raise ValueError(f"{name} row {index}: expected a rule string")
        rule = row.strip()
        kind, _, payload = rule.partition(",")
        try:
            layer = classify(kind, payload)
            if layer not in layers:
                raise ValueError(f"unexpected {layer} rule in this source")
            if name == "adobe":
                if kind not in {"DOMAIN", "DOMAIN-SUFFIX"} or not re.fullmatch(r"[\w-]+(?:\.[\w-]+)*", payload, re.ASCII):
                    raise ValueError("adobe requires a literal exact or suffix domain")
                rule = "+." + payload if kind == "DOMAIN-SUFFIX" else payload
        except ValueError as exc:
            raise ValueError(f"{name} row {index}: {exc}") from exc
        layers[layer].append(rule)
    if not any(layers.values()):
        raise ValueError(f"{name}: empty source")
    header = (f"# Source: {SOURCES[name]}\n"
              "# Attribution: https://github.com/wuuduf/mihomo-rule-layers#数据来源\n")
    result = {}
    for layer, rules in layers.items():
        result[layer] = header + "\n".join(rules) + "\n"
    return result


def download(name, url):
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "mihomo-rule-layers"})
            with urllib.request.urlopen(request, timeout=30) as response:
                body = response.read()
                length = response.headers.get("Content-Length")
                if length is not None and len(body) != int(length):
                    raise OSError("incomplete download")
            return body.decode("utf-8-sig")
        except (OSError, http.client.HTTPException) as exc:
            if attempt == 2:
                raise RuntimeError(f"{name}: download failed") from exc
            time.sleep(2 ** attempt)


def refresh(directory: Path, fetch=None):
    fetch = download if fetch is None else fetch

    def read_one(name):
        return name, split_source(name, fetch(name, SOURCES[name]))

    with ThreadPoolExecutor(max_workers=5) as pool:
        results = dict(pool.map(read_one, SOURCES))
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as temporary:
        stage = Path(temporary) / "new"
        previous = Path(temporary) / "previous"
        for name, layers in results.items():
            (stage / name).mkdir(parents=True)
            for layer, content in layers.items():
                (stage / name / f"{layer}.list").write_bytes(content.encode("utf-8"))
        if directory.exists():
            directory.rename(previous)
        try:
            stage.rename(directory)
        except OSError:
            if previous.exists():
                previous.rename(directory)
            raise


if __name__ == "__main__":
    refresh(ROOT / "rules")
