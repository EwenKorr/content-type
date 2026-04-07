from collections import defaultdict
import logging
import os

from pelican import Writer, signals
from pelican.generators import PelicanTemplateNotFound
from pelican.urlwrappers import URLWrapper
from pelican.utils import get_relative_path, path_to_url, sanitised_join

logger = logging.getLogger(__name__)


class Type(URLWrapper):
    """Class for a new taxonomy: Type."""

    pass


class TypeWriter(Writer):
    """Custom Writer to:

    - hide typed articles in general feeds (FEED_ALL_ATOM, FEED_ALL_RSS)
    - shaarli-style RSS (not yet implemented)
    """

    def write_feed(
        self,
        elements,
        context,
        path=None,
        url=None,
        feed_type="atom",
        override_output=False,
        feed_title=None,
    ):
        """Generate a feed with the list of articles provided

        Return the feed. If no path or output_path is specified, just
        return the feed object.

        :param elements: the articles to put on the feed.
        :param context: the context to get the feed metadata.
        :param path: the path to output.
        :param url: the publicly visible feed URL; if None, path is used
            instead
        :param feed_type: the feed type to use (atom or rss)
        :param override_output: boolean telling if we can override previous
            output with the same name (and if next files written with the same
            name should be skipped to keep that one)
        :param feed_title: the title of the feed.o
        """
        self.site_url = context.get("SITEURL", path_to_url(get_relative_path(path)))

        self.feed_domain = context.get("FEED_DOMAIN")
        self.feed_url = self.urljoiner(self.feed_domain, url or path)

        feed = self._create_new_feed(feed_type, feed_title, context)

        FEED_ATOM = context.get("FEED_ATOM_URL") or context.get("FEED_ATOM", "")
        FEED_RSS = context.get("FEED_RSS_URL") or context.get("FEED_RSS", "")
        FEED_ALL_ATOM = context.get("FEED_ALL_ATOM_URL") or context.get(
            "FEED_ALL_ATOM", ""
        )
        FEED_ALL_RSS = context.get("FEED_ALL_RSS_URL") or context.get(
            "FEED_ALL_RSS", ""
        )

        # FEED_MAX_ITEMS = None means [:None] to get every element
        for element in elements[: self.settings["FEED_MAX_ITEMS"]]:
            if (
                context.get("HIDE_TYPED_ARTICLES_FROM_FEED_ALL", False)
                and (
                    (FEED_ATOM and FEED_ATOM in feed.feed["feed_url"])
                    or (FEED_RSS and FEED_RSS in feed.feed["feed_url"])
                    or (FEED_ALL_ATOM and FEED_ALL_ATOM in feed.feed["feed_url"])
                    or (FEED_ALL_RSS and FEED_ALL_RSS in feed.feed["feed_url"])
                )
                and element.type != Type("article", self.settings)
            ):
                continue

            self._add_item_to_the_feed(feed, element)

        signals.feed_generated.send(context, feed=feed)
        if path:
            complete_path = sanitised_join(self.output_path, path)

            os.makedirs(os.path.dirname(complete_path), exist_ok=True)

            with self._open_w(complete_path, "utf-8", override_output) as fp:
                feed.write(fp, "utf-8")
                logger.info("Writing %s", complete_path)

            signals.feed_written.send(complete_path, context=context, feed=feed)
        return feed


def add_writer(pelican_object):  # noqa: D103
    return TypeWriter


def set_article_type(generator, metadata):
    """Get article type from metadata (or default to article) and set template."""
    type = str(metadata.get("type", "article"))
    type = Type(type, generator.settings)
    metadata["type"] = type
    try:
        template = generator.get_template(type.slug).name or "article.html"
    except PelicanTemplateNotFound:
        template = "article.html"
    metadata["template"] = template.split(".")[0]


def create_types(generator):
    """Generate content types."""
    generator.types = []
    types_dct = defaultdict(list)
    for article in generator.articles:
        types_dct[article.type].append(article)
    generator.types = types_dct


def generate_types_pages(generator, writer):
    """Generate the pages that list articles by type."""
    for type, articles in generator.types.items():
        if type != "article":
            dates = [article for article in generator.dates if article in articles]
            writer.write_file(
                type.save_as,
                generator.get_template("type"),
                generator.context,
                type=type,
                url=type.url,
                articles=articles,
                dates=dates,
                template_name="type",
                blog=True,
                page_name=type.page_name,
                all_articles=generator.articles,
            )


def generate_types_feeds(generator, writer):
    """Generate the feeds that list articles by type."""
    TYPE_FEED_ATOM = generator.settings.get("TYPE_FEED_ATOM")
    TYPE_FEED_RSS = generator.settings.get("TYPE_FEED_RSS")
    TYPE_FEED_ATOM_URL = generator.settings.get("TYPE_FEED_ATOM_URL")
    TYPE_FEED_RSS_URL = generator.settings.get("TYPE_FEED_RSS_URL")

    if TYPE_FEED_ATOM or TYPE_FEED_RSS:
        for type, articles in generator.types.items():
            if type != "article":
                writer.write_feed(
                    articles,
                    generator.context,
                    str(TYPE_FEED_ATOM or TYPE_FEED_RSS).format(slug=type.slug),
                    (
                        TYPE_FEED_ATOM_URL
                        or TYPE_FEED_RSS_URL
                        or TYPE_FEED_ATOM
                        or TYPE_FEED_RSS
                    ).format(slug=type.slug),
                    feed_title=type.name,
                )


def register():  # noqa: D103
    signals.get_writer.connect(add_writer)
    signals.article_generator_context.connect(set_article_type)
    signals.article_generator_finalized.connect(create_types)
    signals.article_writer_finalized.connect(generate_types_pages)
    signals.article_writer_finalized.connect(generate_types_feeds)
