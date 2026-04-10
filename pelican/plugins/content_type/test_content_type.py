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
        self.test_data_path = os.path.join(CUR_DIR, "test_data")

        content_type.register()

        self.settings = get_settings()
        self.settings["CACHE_CONTENT"] = False
        self.settings["FEED_DOMAIN"] = ""
        self.settings["PATH"] = self.test_data_path
        self.settings["PLUGINS"] = [content_type]
        self.settings["FEED_ATOM"] = "feeds/feed.atom.xml"
        self.settings["TYPE_FEED_ATOM"] = "feeds/{slug}.atom.xml"

        context = get_context(self.settings)
        self.generator = ArticlesGenerator(
            context=context,
            settings=self.settings,
            path=self.test_data_path,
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

    override_param_list = (
        (
            {},
            [
                "a-typed-article-this-is-a-boite-a-idee-article.html",
                "a-typed-article-this-is-a-link-article.html",
                "an-article-without-type-is-an-article.html",
            ],
            [
                "a-typed-article-this-is-a-boite-a-idee-article.html",
                "a-typed-article-this-is-a-link-article.html",
                "an-article-without-type-is-an-article.html",
            ],
        ),
        (
            {
                "ARTICLE_TYPED_URL": "{type.slug}/{slug}.html",
                "ARTICLE_TYPED_SAVE_AS": "{date:%Y}/{type.slug}/{slug}.html",
            },
            [
                "boite-a-idees/a-typed-article-this-is-a-boite-a-idee-article.html",
                "link/a-typed-article-this-is-a-link-article.html",
                "an-article-without-type-is-an-article.html",
            ],
            [
                "2026/boite-a-idees/a-typed-article-this-is-a-boite-a-idee-article.html",
                "2026/link/a-typed-article-this-is-a-link-article.html",
                "an-article-without-type-is-an-article.html",
            ],
        ),
    )

    def test_override_url_save_as_typed_articles(self):
        """Test whether the typed articles' url and save_as are overridden."""
        for (
            override_settings,
            expected_url,
            expected_save_as,
        ) in self.override_param_list:
            with self.subTest(
                override_settings=override_settings,
                expected_url=expected_url,
                expected_save_as=expected_save_as,
            ):
                context = get_context(self.settings)
                self.settings.update(**override_settings)
                self.generator = ArticlesGenerator(
                    context=context,
                    settings=self.settings,
                    path=self.test_data_path,
                    theme=self.settings["THEME"],
                    output_path=self.temp_path,
                )
                self.generator.generate_context()
                articles_url = [article.url for article in self.generator.articles]
                articles_save_as = [
                    article.save_as for article in self.generator.articles
                ]
                self.assertEqual(articles_url, expected_url)
                self.assertEqual(articles_save_as, expected_save_as)

    hide_typed_articles_param_list = (
        (
            False,
            [
                'A typed article: this is a "boite-a-idee" article',
                'A typed article: this is a "link" article',
                "An article without type is an article",
            ],
        ),
        (
            True,
            [
                "An article without type is an article",
            ],
        ),
    )

    def test_hide_typed_articles_from_feed_all(self):
        """Test whether the typed articles are hidden if this is what is wanted with the
        HIDE_TYPED_ARTICLES_FROM_FEED_ALL setting.
        """
        for (
            hide_typed_articles_setting,
            expected_titles,
        ) in self.hide_typed_articles_param_list:
            with self.subTest(
                hide_typed_articles_setting=hide_typed_articles_setting,
                expected_titles=expected_titles,
            ):
                rmtree(os.path.join(self.temp_path, "feeds"), ignore_errors=True)
                self.settings["HIDE_TYPED_ARTICLES_FROM_FEED_ALL"] = (
                    hide_typed_articles_setting
                )
                context = get_context(self.settings)
                self.generator = ArticlesGenerator(
                    context=context,
                    settings=self.settings,
                    path=self.test_data_path,
                    theme=self.settings["THEME"],
                    output_path=self.temp_path,
                )
                writer = content_type.TypeWriter(
                    output_path=self.temp_path, settings=self.settings
                )
                self.generator.generate_context()
                feed = writer.write_feed(
                    self.generator.articles,
                    self.generator.context,
                    self.generator.context["FEED_ATOM"],
                    self.generator.context["FEED_ATOM"],
                )
                self.assertEqual(
                    expected_titles, [item["title"] for item in feed.items]
                )

    shaarli_like_param_list = (
        ([], "/a-typed-article-this-is-a-link-article.html"),
        (["link"], "https://codeberg.org/Ewen/content-type/"),
    )

    def test_shaarli_like_articles(self):
        """Test the shaarli-like feeds (link = resource link and added permalink in
        description).
        """
        for (
            shaarli_like_feed_types,
            expected_link,
        ) in self.shaarli_like_param_list:
            with self.subTest(
                shaarli_like_feed_types=shaarli_like_feed_types,
                expected_link=expected_link,
            ):
                rmtree(os.path.join(self.temp_path, "feeds"), ignore_errors=True)
                self.settings["SHAARLI_LIKE_FEED_TYPES"] = shaarli_like_feed_types
                context = get_context(self.settings)
                self.generator = ArticlesGenerator(
                    context=context,
                    settings=self.settings,
                    path=self.test_data_path,
                    theme=self.settings["THEME"],
                    output_path=self.temp_path,
                )
                writer = content_type.TypeWriter(
                    output_path=self.temp_path, settings=self.settings
                )
                self.generator.generate_context()
                feed = writer.write_feed(
                    self.generator.types["link"],
                    self.generator.context,
                    "feeds/link.atom.xml",
                    "feeds/link.atom.xml",
                )
                self.assertEqual(expected_link, feed.items[0]["link"])
                assertion = (
                    self.assertIn if shaarli_like_feed_types else self.assertNotIn
                )
                assertion("Permalink", feed.items[0]["content"])

    def test_write_feeds(self):
        """Test whether the feed for each type is written."""
        feeds_expected = ["feeds/boite-a-idees.atom.xml", "feeds/link.atom.xml"]
        writer = content_type.TypeWriter(
            output_path=self.temp_path, settings=self.settings
        )
        self.generator.generate_context()
        # Don't `generate_output` to not having to bother with templates etc.
        # Only generate_feeds and run the method called by
        # signals.article_writer_finalized
        self.generator.generate_feeds(writer)
        content_type.generate_types_feeds(self.generator, writer)

        for feed in feeds_expected:
            path = os.path.join(self.temp_path, feed)
            self.assertTrue(os.path.isfile(path))
