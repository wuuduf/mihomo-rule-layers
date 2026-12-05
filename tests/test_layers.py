import tempfile
import unittest
from pathlib import Path

import build


def entries(text):
    return [
        line.strip() for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


class SplitRuleTests(unittest.TestCase):
    def test_mixed_classical_source_preserves_domain_and_ip_semantics(self):
        domain = [
            "DOMAIN,api.example.com",
            "DOMAIN-SUFFIX,media.example.com",
            "DOMAIN-KEYWORD,example",
        ]
        ip = [
            "IP-CIDR,192.0.2.0/24,no-resolve",
            "IP-CIDR6,2001:db8::/32",
            "IP-ASN,64496,no-resolve",
        ]
        mixed = "\n".join([domain[0], ip[0], domain[1], ip[1], domain[2], ip[2]])
        layers = build.split_source("AI_domain", mixed)
        self.assertEqual(set(layers), {"domain", "ip"})
        self.assertEqual(entries(layers["domain"]), domain)
        self.assertEqual(entries(layers["ip"]), ip)

    def test_domain_provider_preserves_exact_and_suffix_boundaries(self):
        layers = build.split_source("adobe", "DOMAIN,one.example.com\nDOMAIN-SUFFIX,tree.example.com")
        self.assertEqual(set(layers), {"domain"})
        self.assertCountEqual(entries(layers["domain"]), ["one.example.com", "+.tree.example.com"])

    def test_residual_rules_keep_process_and_url_conditions(self):
        residual = ["PROCESS-NAME,example-player", "URL-REGEX,^https://example[.]com/media"]
        layers = build.split_source(
            "ProxyMedia", "\n".join(["DOMAIN,example.com", *residual, "IP-CIDR,192.0.2.1/32"])
        )
        self.assertEqual(entries(layers["domain"]), ["DOMAIN,example.com"])
        self.assertEqual(entries(layers["process"]), residual)
        self.assertEqual(entries(layers["ip"]), ["IP-CIDR,192.0.2.1/32"])

    def test_unknown_rule_type_rejects_the_source(self):
        text = "DOMAIN,example.com\nEXAMPLE-UNKNOWN,example\nIP-CIDR,192.0.2.0/24"
        with self.assertRaises(ValueError):
            build.split_source("AI_domain", text)

    def test_removing_last_ip_rule_publishes_empty_ip_layer(self):
        layers = build.split_source("AI_domain", "DOMAIN,example.com")
        self.assertEqual(entries(layers["ip"]), [])
        self.assertEqual(entries(layers["domain"]), ["DOMAIN,example.com"])

    def test_empty_source_is_rejected(self):
        with self.assertRaises(ValueError):
            build.split_source("AI_domain", "# no payload")

    def test_yaml_payload_is_split_like_a_text_source(self):
        source = "payload:\n  - 'IP-ASN,64496,no-resolve'\n  - 'DOMAIN,example.com'\n"
        layers = build.split_source("ClaudeCode", source)
        self.assertEqual(entries(layers["domain"]), ["DOMAIN,example.com"])
        self.assertEqual(entries(layers["ip"]), ["IP-ASN,64496,no-resolve"])

    def test_failed_refresh_preserves_existing_outputs(self):
        def fetch(name, url):
            if name == "ClaudeCode":
                return "payload:\n  - 'DOMAIN,example.com'\n  - 'IP-ASN,64496'\n"
            if name == "adobe":
                raise OSError("test source unavailable")
            source = "DOMAIN,example.com\nIP-CIDR,192.0.2.0/24\n"
            if name == "ProxyMedia":
                source += "PROCESS-NAME,example-player\n"
            return source

        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "rules"
            baseline = directory / "AI_domain" / "ip.list"
            baseline.parent.mkdir(parents=True)
            baseline.write_text("IP-CIDR,192.0.2.0/24\n")
            with self.assertRaises((OSError, RuntimeError, ValueError)):
                build.refresh(directory, fetch)
            self.assertEqual([p for p in directory.rglob("*") if p.is_file()], [baseline])
            self.assertEqual(baseline.read_text(), "IP-CIDR,192.0.2.0/24\n")
