import os
from shutil import rmtree
from tempfile import mkdtemp
import unittest

import content_type
from pelican.generators import ArticlesGenerator
from pelican.tests.support import get_context, get_settings

CUR_DIR = os.path.dirname(__file__)


class TestContentType(unittest.TestCase):  # noqa: D101
    @classmethod
    def setUpClass(cls):  # noqa: D102
        cls.temp_path = mkdtemp(prefix="pelicantests.")
        test_data_path = os.path.join(CUR_DIR, "test_data")

        content_type.register()

        settings = get_settings()
        settings["CACHE_CONTENT"] = False
        settings["PLUGINS"] = [content_type]
        settings["PATH"] = test_data_path

        context = get_context(settings)
        cls.generator = ArticlesGenerator(
            context=context,
            settings=settings,
            path=test_data_path,
            theme=settings["THEME"],
            output_path=cls.temp_path,
        )
        cls.generator.generate_context()
        cls.types = {
            content_type.name: content_type for content_type in cls.generator.types
        }

    @classmethod
    def tearDownClass(cls):  # noqa: D102
        rmtree(cls.temp_path)

    def test_generate_types(self):
        """Test whether the types are generated on typed articles."""
        types_expected = ["article", "boîte à idées", "link"]
        types_generated = list(self.types.keys())
        self.assertEqual(sorted(types_generated), sorted(types_expected))

    def test_assign_articles_to_types(self):  # noqa: D102
        for _, articles in self.generator.types.items():
            self.assertEqual(len(articles), 1)
