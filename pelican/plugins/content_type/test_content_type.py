import os
from shutil import rmtree
from tempfile import mkdtemp
import unittest

import content_type
from pelican.generators import ArticlesGenerator
from pelican.tests.support import get_context, get_settings

CUR_DIR = os.path.dirname(__file__)


class TestContentType(unittest.TestCase):  # noqa: D101
    def setUp(self):  # noqa: D102
        self.temp_path = mkdtemp(prefix="pelicantests.")
        test_data_path = os.path.join(CUR_DIR, "test_data")

        content_type.register()

        self.settings = get_settings()
        self.settings["CACHE_CONTENT"] = False
        self.settings["PLUGINS"] = [content_type]
        self.settings["PATH"] = test_data_path

        context = get_context(self.settings)
        self.generator = ArticlesGenerator(
            context=context,
            settings=self.settings,
            path=test_data_path,
            theme=self.settings["THEME"],
            output_path=self.temp_path,
        )

    def tearDown(self):  # noqa: D102
        rmtree(self.temp_path)

    def test_generate_types(self):
        """Test whether the types are generated on typed articles."""
        types_expected = ["article", "boîte à idées", "link"]
        self.generator.generate_context()
        types = {
            content_type.name: content_type for content_type in self.generator.types
        }
        types_generated = list(types.keys())
        self.assertEqual(sorted(types_generated), sorted(types_expected))

    def test_assign_articles_to_types(self):  # noqa: D102
        self.generator.generate_context()
        for _, articles in self.generator.types.items():
            self.assertEqual(len(articles), 1)
