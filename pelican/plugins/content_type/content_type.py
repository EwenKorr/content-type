from collections import defaultdict
import logging
import os

from feedgenerator import Rss201rev2Feed, get_tag_uri
from markupsafe import Markup

from pelican import Writer, signals
from pelican.generators import PelicanTemplateNotFound
from pelican.urlwrappers import URLWrapper
from pelican.utils import (
    get_relative_path,
    path_to_url,
    sanitised_join,
    set_date_tzinfo,
)

logger = logging.getLogger(__name__)


class Type(URLWrapper):
    """Class for a new taxonomy: Type."""

    pass


class TypeWriter(Writer):
    """Custom Writer to:

    - hide typed articles in general feeds (FEED_ALL_ATOM, FEED_ALL_RSS)
    - shaarli-style RSS (the item's link is not the article but the resource it is
      pointing to)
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

    def _add_item_to_the_feed(self, feed, item):
        title = Markup(item.title).striptags()
        link = self.urljoiner(self.site_url, item.url)

        if self.settings["FEED_APPEND_REF"]:
            link = link + "?ref=feed"

        if isinstance(feed, Rss201rev2Feed):
            # RSS feeds use a single tag called 'description' for both the full
            # content and the summary
            content = None
            if self.settings.get("RSS_FEED_SUMMARY_ONLY"):
                description = item.summary
            else:
                description = item.get_content(self.site_url)

        else:
            # Atom feeds have two different tags for full content (called
            # 'content' by feedgenerator) and summary (called 'description' by
            # feedgenerator).
            #
            # It does not make sense to have the summary be the
            # exact same thing as the full content. If we detect that
            # they are we just remove the summary.
            content = item.get_content(self.site_url)
            description = item.summary
            if description == content:
                description = None

        categories = []
        if hasattr(item, "category"):
            categories.append(item.category)
        if hasattr(item, "tags"):
            categories.extend(item.tags)

        if (
            (shaarli_types := self.settings.get("SHAARLI_LIKE_FEED_TYPES"))
            and item.type.name in shaarli_types
            and item.link
        ):
            if content:
                content += f'\n\n— <a href="{link}">Permalink</a>'
            if description:
                description += f'\n\n— <a href="{link}">Permalink</a>'
            link = item.link

        feed.add_item(
            title=title,
            link=link,
            unique_id=get_tag_uri(link, item.date),
            description=description,
            content=content,
            categories=categories or None,
            author_name=getattr(item, "author", ""),
            pubdate=set_date_tzinfo(item.date, self.settings.get("TIMEZONE", None)),
            updateddate=set_date_tzinfo(
                item.modified, self.settings.get("TIMEZONE", None)
            )
            if hasattr(item, "modified")
            else None,
        )


def add_writer(pelican_object):  # noqa: D103
    return TypeWriter


def set_article_type(generator, metadata):
    """Get article type from metadata (or default to article) and update metadata."""
    type = str(metadata.get("type", "article"))
    type = Type(type, generator.settings)
    metadata["type"] = type
    try:
        template = generator.get_template(type.slug).name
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


def update_save_as(generator):
    """Set a custom url and save_as for typed articles.
    We need to copy Pelican's Content._expand_settings.
    """
    for article in generator.articles:
        if article.type.name != "article" and (
            generator.settings.get("ARTICLE_TYPED_URL")
        ):
            article.override_url = article._expand_settings("TYPED_URL")
        if article.type.name != "article" and (
            generator.settings.get("ARTICLE_TYPED_SAVE_AS")
        ):
            article.override_save_as = article._expand_settings("TYPED_SAVE_AS")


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
    signals.article_generator_finalized.connect(update_save_as)
    signals.article_writer_finalized.connect(generate_types_pages)
    signals.article_writer_finalized.connect(generate_types_feeds)
