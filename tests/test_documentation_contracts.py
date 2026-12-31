"""Mechanical contracts for the repository's human-facing documentation."""

import json
import re
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

from app_config import DEFAULT_CONFIG, validate_config_structure


ROOT = Path(__file__).resolve().parents[1]
MARKDOWN_LINK = re.compile(r"\]\(([^)\r\n]+)\)")
HTML_LINK = re.compile(r"""\b(?:href|src)=["']([^"']+)["']""")


def documentation_files():
    return sorted({
        *ROOT.glob("README*.md"),
        *ROOT.glob("docs/**/*.md"),
        *ROOT.glob("frontend/README*.md"),
    })


class DocumentationContractsTests(unittest.TestCase):
    def test_local_markdown_and_html_links_resolve(self):
        for document in documentation_files():
            text = document.read_text(encoding="utf-8")
            references = [
                *(match.group(1).split(' "', 1)[0] for match in MARKDOWN_LINK.finditer(text)),
                *(match.group(1) for match in HTML_LINK.finditer(text)),
            ]
            for reference in references:
                parsed = urlsplit(reference)
                if parsed.scheme or parsed.netloc or not parsed.path:
                    continue
                if parsed.path.startswith("/"):
                    continue
                target = (document.parent / unquote(parsed.path)).resolve()
                with self.subTest(document=str(document.relative_to(ROOT)), link=reference):
                    self.assertTrue(target.is_relative_to(ROOT), "link escapes repository")
                    self.assertTrue(target.is_file(), "broken local documentation link")

    def test_bilingual_configuration_examples(self):
        blocks = re.compile(r"^```json\n(.*?)^```", re.MULTILINE | re.DOTALL)
        for topic in ("configuration", "proxy-pool", "adspower-cli"):
            examples = []
            for suffix in (".md", ".en.md"):
                document = ROOT / "docs" / (topic + suffix)
                configs = []
                for index, raw in enumerate(blocks.findall(document.read_text(encoding="utf-8")), 1):
                    with self.subTest(document=document.name, example=index):
                        config = json.loads(raw)
                        self.assertFalse(set(config) - set(DEFAULT_CONFIG))
                        validate_config_structure(config)
                        configs.append(config)
                self.assertTrue(configs, document.name)
                examples.append(configs)
            self.assertEqual(examples[0], examples[1], msg=topic)

    def test_full_config_example_tracks_all_supported_keys(self):
        example = json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))
        self.assertEqual(set(example), set(DEFAULT_CONFIG))
        self.assertEqual(set(validate_config_structure(example)), set(DEFAULT_CONFIG))

    def test_docker_config_example_contains_only_supported_keys(self):
        example = json.loads((ROOT / "config.docker.example.json").read_text(encoding="utf-8"))
        self.assertFalse(set(example) - set(DEFAULT_CONFIG))
        self.assertEqual(set(validate_config_structure(example)), set(DEFAULT_CONFIG))


if __name__ == "__main__":
    unittest.main()
