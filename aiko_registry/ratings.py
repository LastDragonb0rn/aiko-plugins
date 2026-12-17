"""Ratings: one GitHub Discussion per plugin, counted into a signed file.

Each listed plugin has a discussion in this repository's "Announcements"
category, so only maintainers (and this workflow) open them while anyone can
react and comment. A vote is a 👍 or 👎 reaction on the discussion's first
post; a review is a comment. The publish workflow counts them and writes
`v1/ratings.json` beside the index:

    {"signatures": [...], "signed": {"schema": "aiko.registry.ratings/1",
     "generated_at": "...", "plugins": {"chess": {"up": 12, "down": 1,
     "endorsed": true, "comments": 3, "downloads": 240, "url": "https://github.com/.../discussions/7"}}}}

What is not counted: the owner of the plugin's source repository voting on
their own plugin, bots, accounts younger than `MIN_ACCOUNT_AGE_DAYS`, and an
account that gave both 👍 and 👎. One account is one vote; GitHub already
allows only one reaction of a kind per account.

Aiko's maintainers (`policy/publishers.json` "maintainers") are the
exception: their vote always counts, on their own plugins too, and a 👍 from
one of them (with no 👎 from another) marks the plugin `"endorsed": true`,
which the store shows as "Approved by Aiko's developer".

`downloads` is the sum of the listed packages' release download counters. It
also counts updates and reinstalls and anyone can inflate it, so the store
shows it only as an approximate, secondary number.

The ratings never change the index or its serial; Core reads them separately
and simply shows nothing when they are missing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

from . import RATINGS_SCHEMA, REGISTRY_REPO
from .github import GitHubError, graphql, release
from .listing import Listing, Policy, load

MIN_ACCOUNT_AGE_DAYS = 30
CATEGORY_SLUG = "announcements"
MARKER = re.compile(r"<!--\s*aiko-plugin:\s*([a-z0-9][a-z0-9-]*)\s*-->")
UP, DOWN = "THUMBS_UP", "THUMBS_DOWN"


@dataclass(frozen=True)
class Voter:
    login: str
    created_at: str  # ISO 8601, from GitHub
    bot: bool = False


@dataclass
class Thread:
    """A plugin's discussion, as far as the count needs it."""

    plugin_id: str
    number: int
    url: str
    comments: int
    up: list[Voter]
    down: list[Voter]


def plugin_of(body: str) -> str | None:
    """The plugin id a discussion's hidden marker names."""
    m = MARKER.search(body or "")
    return m.group(1) if m else None


def _parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def tally(
    thread: Thread, *, owner: str, now: datetime, maintainers: frozenset[str] = frozenset()
) -> dict[str, Any]:
    """The 👍 and 👎 that count, and whether a maintainer endorsed it,
    by the rules in this module's docstring."""
    oldest = now - timedelta(days=MIN_ACCOUNT_AGE_DAYS)
    staff = {m.lower() for m in maintainers}

    def counted(voters: list[Voter]) -> set[str]:
        out = set()
        for v in voters:
            login = v.login.lower()
            if v.bot or not login:
                continue
            if login not in staff and (
                login == owner.lower() or _parse_time(v.created_at) > oldest
            ):
                continue
            out.add(login)
        return out

    up, down = counted(thread.up), counted(thread.down)
    both = up & down
    up, down = up - both, down - both
    return {"up": len(up), "down": len(down), "endorsed": bool(up & staff) and not down & staff}


def downloads(listing: Listing, fetch_release: Callable[[str, str], dict[str, Any]] = release) -> int:
    """The download counter summed over the listing's packages."""
    total = 0
    for version in listing.versions:
        rel = version["release"]
        name = Path(urlparse(version["artifact"]["url"]).path).name
        try:
            assets = fetch_release(rel["repo"], rel["tag"]).get("assets") or []
        except GitHubError:
            continue
        total += sum(int(a.get("download_count") or 0) for a in assets if a.get("name") == name)
    return total


def build(
    listings: list[Listing],
    threads: dict[str, Thread],
    *,
    now: datetime,
    fetch_release: Callable[[str, str], dict[str, Any]] = release,
    maintainers: frozenset[str] = frozenset(),
) -> dict[str, Any]:
    """The `signed` part of the ratings file."""
    plugins: dict[str, Any] = {}
    for listing in listings:
        thread = threads.get(listing.id)
        if thread is None:
            continue
        owner = listing.plugin["source"]["repo"].split("/")[0]
        plugins[listing.id] = {
            **tally(thread, owner=owner, now=now, maintainers=maintainers),
            "comments": thread.comments,
            "downloads": downloads(listing, fetch_release),
            "url": thread.url,
        }
    return {
        "schema": RATINGS_SCHEMA,
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "plugins": plugins,
    }


# `{female|male}` choices in a listing's texts (Core resolves them for the
# active character); a discussion on GitHub reads the first, her form.
_CHOICE = re.compile(r"\{([^{}|\n]*)\|([^{}|\n]*)\}")


def _hers(text: str) -> str:
    return _CHOICE.sub(lambda m: m.group(1), text)


def discussion_body(listing: Listing) -> str:
    p = listing.plugin
    return (
        f"<!-- aiko-plugin:{listing.id} -->\n"
        f"**{_hers(p['name']['en'])}** · {_hers(p['name']['uk'])} · {_hers(p['name']['ru'])}\n\n"
        f"{_hers(p['description']['en'])}\n\n"
        "**Rate this plugin:** react to this post with 👍 if you like it, 👎 if you do not. "
        "One vote per account; you can change it any time. "
        "Write a review or a problem as a comment below.\n\n"
        f"Source: https://github.com/{p['source']['repo']}"
    )


# ---- GitHub ------------------------------------------------------------------

_VOTERS = """
  up: reactions(content: THUMBS_UP, first: 100) {
    pageInfo { hasNextPage endCursor }
    nodes { user { login createdAt } }
  }
  down: reactions(content: THUMBS_DOWN, first: 100) {
    pageInfo { hasNextPage endCursor }
    nodes { user { login createdAt } }
  }
"""

_DISCUSSIONS = """
query($owner: String!, $name: String!, $after: String) {
  repository(owner: $owner, name: $name) {
    id
    discussionCategories(first: 25) { nodes { id slug } }
    discussions(first: 50, after: $after) {
      pageInfo { hasNextPage endCursor }
      nodes {
        id number url body
        category { slug }
        comments { totalCount }
        %s
      }
    }
  }
}
""" % _VOTERS

_MORE_VOTERS = """
query($id: ID!, $content: ReactionContent!, $after: String) {
  node(id: $id) {
    ... on Discussion {
      reactions(content: $content, first: 100, after: $after) {
        pageInfo { hasNextPage endCursor }
        nodes { user { login createdAt } }
      }
    }
  }
}
"""

_CREATE = """
mutation($repo: ID!, $category: ID!, $title: String!, $body: String!) {
  createDiscussion(input: {repositoryId: $repo, categoryId: $category, title: $title, body: $body}) {
    discussion { id number url body category { slug } comments { totalCount } %s }
  }
}
""" % _VOTERS


def _voters(conn: dict[str, Any]) -> list[Voter]:
    out = []
    for node in conn.get("nodes") or []:
        user = node.get("user")
        if not user:  # a deleted account or a bot (bots are not Users)
            continue
        out.append(Voter(login=user["login"], created_at=user["createdAt"]))
    return out


def _all_voters(
    node: dict[str, Any], key: str, content: str, gql: Callable[..., dict[str, Any]]
) -> list[Voter]:
    conn = node[key]
    voters = _voters(conn)
    while conn["pageInfo"]["hasNextPage"]:
        conn = gql(
            _MORE_VOTERS,
            {"id": node["id"], "content": content, "after": conn["pageInfo"]["endCursor"]},
        )["node"]["reactions"]
        voters += _voters(conn)
    return voters


def _thread(node: dict[str, Any], plugin_id: str, gql: Callable[..., dict[str, Any]]) -> Thread:
    return Thread(
        plugin_id=plugin_id,
        number=node["number"],
        url=node["url"],
        comments=node["comments"]["totalCount"],
        up=_all_voters(node, "up", UP, gql),
        down=_all_voters(node, "down", DOWN, gql),
    )


def fetch_threads(
    listings: list[Listing],
    *,
    repo: str = REGISTRY_REPO,
    create: bool = False,
    gql: Callable[..., dict[str, Any]] = graphql,
) -> dict[str, Thread]:
    """Every plugin's discussion; with `create`, open the missing ones."""
    owner, name = repo.split("/")
    threads: dict[str, Thread] = {}
    after = None
    repo_id = category_id = None
    while True:
        data = gql(_DISCUSSIONS, {"owner": owner, "name": name, "after": after})["repository"]
        repo_id = data["id"]
        for c in data["discussionCategories"]["nodes"]:
            if c["slug"] == CATEGORY_SLUG:
                category_id = c["id"]
        page = data["discussions"]
        for node in page["nodes"]:
            if (node.get("category") or {}).get("slug") != CATEGORY_SLUG:
                continue
            plugin_id = plugin_of(node["body"])
            # The oldest discussion for a plugin wins; a duplicate is ignored.
            if plugin_id and (
                plugin_id not in threads or node["number"] < threads[plugin_id].number
            ):
                threads[plugin_id] = _thread(node, plugin_id, gql)
        if not page["pageInfo"]["hasNextPage"]:
            break
        after = page["pageInfo"]["endCursor"]
    if create:
        if category_id is None:
            raise GitHubError(f"{repo} has no '{CATEGORY_SLUG}' discussion category")
        for listing in listings:
            if listing.id in threads:
                continue
            node = gql(
                _CREATE,
                {
                    "repo": repo_id,
                    "category": category_id,
                    "title": f"{listing.plugin['name']['en']} ({listing.id})",
                    "body": discussion_body(listing),
                },
            )["createDiscussion"]["discussion"]
            threads[listing.id] = _thread(node, listing.id, gql)
    return threads


def ratings(root: Path, *, create: bool = False, now: datetime | None = None) -> dict[str, Any]:
    """Count every listed plugin's votes from GitHub."""
    listings = load(root)
    threads = fetch_threads(listings, create=create)
    return build(
        listings,
        threads,
        now=now or datetime.now(UTC),
        maintainers=Policy.load(root).maintainers,
    )
