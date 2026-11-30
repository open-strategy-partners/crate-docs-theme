# -*- coding: utf-8; -*-
#
# Licensed to Crate (https://crate.io) under one or more contributor
# license agreements.  See the NOTICE file distributed with this work for
# additional information regarding copyright ownership.  Crate licenses
# this file to you under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.  You may
# obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
# WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.  See the
# License for the specific language governing permissions and limitations
# under the License.
#
# However, if you have executed another commercial license agreement
# with Crate these terms will supersede the license and you may use the
# software solely pursuant to the terms of the relevant commercial agreement.
"""
Schema.org structured data (JSON-LD) for documentation pages.

Each HTML page gets one ``<script type="application/ld+json">`` element
with a ``@graph`` of:

- ``Organization``: the same block cratedb.com publishes site-wide, with
  the same ``@id``, so search engines and AI assistants connect the
  documentation to the company.
- ``TechArticle``: built from the page title, the meta description, and
  the date of the last Git commit that touched the page (provided by
  ``sphinx-last-updated-by-git``).
- ``BreadcrumbList``: built from the table of contents path to the page.

The markup is exposed to templates as ``crate_structured_data``.
"""
import datetime as dt
import html
import json
import re
import typing as t
from urllib.parse import urljoin

import sphinx.application

ORGANIZATION_ID = "https://cratedb.com/#organization"

ORGANIZATION = {
    "@type": "Organization",
    "@id": ORGANIZATION_ID,
    "name": "Crate.io",
    "alternateName": ["CrateDB"],
    "legalName": "Crate.io AG",
    "url": "https://cratedb.com/",
    "logo": {
        "@type": "ImageObject",
        "url": "https://cratedb.com/hubfs/logos/CrateDB-logo.png",
        "width": 1830,
        "height": 539,
    },
    "description": (
        "CrateDB is a real-time analytics database for your operational data: "
        "a single database, under your control, owned and governed in Europe. "
        "Time series, asset data, text, and vectors answer in one SQL query, "
        "for many applications at once. You decide where it runs and what you spend."
    ),
    "address": {
        "@type": "PostalAddress",
        "addressLocality": "Vaduz",
        "addressCountry": "LI",
    },
    "foundingLocation": {
        "@type": "Place",
        "name": "Dornbirn, Austria",
        "address": {
            "@type": "PostalAddress",
            "addressLocality": "Dornbirn",
            "addressCountry": "AT",
        },
    },
    "areaServed": "Worldwide",
    "employee": [
        {
            "@type": "Person",
            "name": "Robert Ekstrom",
            "jobTitle": "CEO",
            "worksFor": {"@id": "https://cratedb.com/#organization"},
        },
        {
            "@type": "Person",
            "name": "Sebastian Utz",
            "jobTitle": "CTO",
            "worksFor": {"@id": "https://cratedb.com/#organization"},
        },
    ],
    "brand": {
        "@type": "Brand",
        "name": "CrateDB",
        "url": "https://cratedb.com/",
    },
    "sameAs": [
        "https://github.com/crate",
        "https://www.linkedin.com/company/crateio/",
        "https://x.com/cratedb",
        "https://bsky.app/profile/cratedb.com",
        "https://www.youtube.com/@CrateDB",
    ],
    "contactPoint": {
        "@type": "ContactPoint",
        "contactType": "sales",
        "url": "https://cratedb.com/contact",
        "availableLanguage": ["English", "German"],
    },
}

# Pages without own content, which only get the Organization block.
SKIP_ARTICLE_PAGES = {"search", "genindex", "py-modindex"}

META_DESCRIPTION_PATTERN = re.compile(
    r'<meta\s+name="description"\s+content="([^"]*)"', re.IGNORECASE
)


def _page_url(context: t.Dict[str, t.Any], pagename: str) -> t.Optional[str]:
    base = context.get("custom_baseurl")
    if not base:
        return None
    return f"{base}{pagename}.html"


def _meta_description(context: t.Dict[str, t.Any]) -> t.Optional[str]:
    match = META_DESCRIPTION_PATTERN.search(context.get("metatags") or "")
    if not match:
        return None
    return html.unescape(match.group(1)).strip() or None


def _date_modified(app: sphinx.application.Sphinx, pagename: str) -> t.Optional[str]:
    data = getattr(app.env, "git_last_updated", {}).get(pagename)
    if not data or data[0] is None:
        return None
    timestamp = int(data[0])
    return dt.datetime.fromtimestamp(timestamp, dt.timezone.utc).isoformat()


def _plain(text: t.Optional[str]) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text or "")).strip()


def _breadcrumbs(
    context: t.Dict[str, t.Any], page_url: str, title: str
) -> t.Optional[t.Dict[str, t.Any]]:
    # Sphinx leaves the home page out of `parents`, so the trail starts there.
    home_url = context.get("custom_baseurl")
    home_title = _plain(context.get("docstitle"))
    items = []
    if home_url and home_title and page_url != f"{home_url}index.html":
        items.append((home_title, home_url))
    for parent in context.get("parents") or []:
        items.append((_plain(parent.get("title")), urljoin(page_url, parent.get("link", ""))))
    items.append((title, page_url))
    if len(items) < 2:
        return None
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": position, "name": name, "item": url}
            for position, (name, url) in enumerate(items, start=1)
        ],
    }


def build_graph(
    app: sphinx.application.Sphinx,
    pagename: str,
    context: t.Dict[str, t.Any],
    doctree: t.Any,
) -> t.List[t.Dict[str, t.Any]]:
    graph: t.List[t.Dict[str, t.Any]] = [ORGANIZATION]

    page_url = _page_url(context, pagename)
    if doctree is None or page_url is None or pagename in SKIP_ARTICLE_PAGES:
        return graph

    title = _plain(context.get("title"))
    article: t.Dict[str, t.Any] = {
        "@type": "TechArticle",
        "@id": f"{page_url}#article",
        "url": page_url,
        "headline": title,
        "inLanguage": app.config.language or "en",
        "isPartOf": {
            "@type": "WebSite",
            "name": _plain(context.get("docstitle")) or app.config.project,
            "url": context.get("custom_baseurl"),
        },
        "publisher": {"@id": ORGANIZATION_ID},
        "author": {"@id": ORGANIZATION_ID},
    }
    description = _meta_description(context)
    if description:
        article["description"] = description
    date_modified = _date_modified(app, pagename)
    if date_modified:
        article["dateModified"] = date_modified
    graph.append(article)

    breadcrumbs = _breadcrumbs(context, page_url, title)
    if breadcrumbs:
        graph.append(breadcrumbs)

    return graph


def render(graph: t.List[t.Dict[str, t.Any]]) -> str:
    payload = json.dumps(
        {"@context": "https://schema.org", "@graph": graph},
        ensure_ascii=False,
        indent=2,
    )
    # Keep the JSON from closing the surrounding script element.
    payload = payload.replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{payload}\n</script>'


def html_page_context(
    app: sphinx.application.Sphinx,
    pagename: str,
    templatename: str,
    context: t.Dict[str, t.Any],
    doctree: t.Any,
) -> None:
    """
    Add the structured data to the template context.

    Registered with a late priority, so the meta description from
    `sphinxext.opengraph` is already part of `metatags`.
    """
    context["crate_structured_data"] = render(build_graph(app, pagename, context, doctree))


def setup(app: sphinx.application.Sphinx) -> None:
    app.connect("html-page-context", html_page_context, priority=900)
