import hashlib
from datetime import UTC, datetime

import pytest

from aiko_registry.canonical import RATINGS_CONTEXT, signing_payload
from aiko_registry.listing import Listing
from aiko_registry.ratings import (
    Thread,
    Voter,
    build,
    discussion_body,
    fetch_threads,
    plugin_of,
    tally,
)
from aiko_registry.sign import SignatureError, generate, sign, verify

from conftest import plugin_file, version_file

NOW = datetime(2026, 12, 12, 20, 0, tzinfo=UTC)
OLD = "2020-01-01T00:00:00Z"
NEW = "2026-12-01T00:00:00Z"  # 11 days before NOW


def thread(up=(), down=(), **over) -> Thread:
    data = dict(plugin_id="dice", number=1, url="https://github.com/r/d/discussions/1",
                comments=0, up=list(up), down=list(down))
    data.update(over)
    return Thread(**data)


def test_one_account_one_vote_and_old_accounts_count():
    t = thread(up=[Voter("ann", OLD), Voter("bob", OLD)], down=[Voter("cid", OLD)])
    assert tally(t, owner="someone", now=NOW) == {"up": 2, "down": 1, "endorsed": False}


def test_owner_young_accounts_and_bots_are_not_counted():
    t = thread(
        up=[Voter("Someone", OLD), Voter("fresh", NEW), Voter("robot", OLD, bot=True),
            Voter("ann", OLD)],
    )
    assert tally(t, owner="someone", now=NOW) == {"up": 1, "down": 0, "endorsed": False}


def test_an_account_with_both_reactions_counts_for_neither():
    t = thread(up=[Voter("ann", OLD)], down=[Voter("ann", OLD), Voter("bob", OLD)])
    assert tally(t, owner="someone", now=NOW) == {"up": 0, "down": 1, "endorsed": False}


STAFF = frozenset({"LastDragonb0rn", "haizerdev"})


def test_a_maintainer_always_counts_and_their_thumbs_up_endorses():
    # On their own plugin (they own the source repo) and with a new account.
    t = thread(up=[Voter("lastdragonb0rn", NEW), Voter("ann", OLD)])
    assert tally(t, owner="LastDragonb0rn", now=NOW, maintainers=STAFF) == {
        "up": 2, "down": 0, "endorsed": True,
    }
    # Someone else's plugin: a maintainer's thumbs up approves it.
    t = thread(up=[Voter("HaizerDev", OLD)])
    assert tally(t, owner="someone", now=NOW, maintainers=STAFF)["endorsed"] is True


def test_a_maintainer_thumbs_down_cancels_the_endorsement():
    t = thread(up=[Voter("haizerdev", OLD)], down=[Voter("lastdragonb0rn", OLD)])
    got = tally(t, owner="someone", now=NOW, maintainers=STAFF)
    assert got == {"up": 1, "down": 1, "endorsed": False}
    # A thumbs up from someone who is not a maintainer endorses nothing.
    assert tally(thread(up=[Voter("ann", OLD)]), owner="x", now=NOW, maintainers=STAFF)[
        "endorsed"
    ] is False


def test_the_real_policy_names_the_maintainers():
    from aiko_registry.listing import Policy
    from conftest import ROOT

    assert {"LastDragonb0rn", "haizerdev"} <= Policy.load(ROOT).maintainers


def test_marker_names_the_plugin():
    assert plugin_of("<!-- aiko-plugin:game-body -->\nhello") == "game-body"
    assert plugin_of("no marker") is None


def listing(plugin_id="dice") -> Listing:
    return Listing(plugin=plugin_file(plugin_id), versions=(version_file(plugin_id, "1.1.0"),
                                                             version_file(plugin_id, "1.0.0")))


def test_build_sums_downloads_and_skips_plugins_without_a_discussion():
    def fake_release(repo, tag):
        assert repo == "someone/aiko-dice"
        return {"assets": [
            {"name": f"dice-{tag[1:]}.aiko", "download_count": 10 if tag == "v1.1.0" else 5},
            {"name": "other.zip", "download_count": 999},
        ]}

    signed = build(
        [listing("dice"), listing("cat")],
        {"dice": thread(up=[Voter("ann", OLD)], comments=2)},
        now=NOW,
        fetch_release=fake_release,
    )
    assert signed == {
        "schema": "aiko.registry.ratings/1",
        "generated_at": "2026-12-12T20:00:00Z",
        "plugins": {"dice": {"up": 1, "down": 0, "endorsed": False, "comments": 2, "downloads": 15,
                             "url": "https://github.com/r/d/discussions/1"}},
    }


def test_ratings_payload_is_pinned_and_differs_from_the_index_one():
    # Core checks the same digest (tests/test_plugin_store.py in Aiko).
    signed = {"schema": "aiko.registry.ratings/1", "generated_at": "x", "plugins": {}}
    payload = signing_payload(signed, RATINGS_CONTEXT)
    assert payload.startswith(b"aiko.registry.ratings/1\x00")
    assert hashlib.sha256(payload).hexdigest() == PINNED


PINNED = "859ebe54488815fc23c63f11abad7d572458026089792648f7e5cf8abeb8db32"


def test_an_index_signature_does_not_verify_as_ratings():
    private, public = generate()
    envelope = sign({"plugins": {}}, keyid="k", private_b64=private)
    with pytest.raises(SignatureError):
        verify(envelope, {"k": public}, context=RATINGS_CONTEXT)
    ok = sign({"plugins": {}}, keyid="k", private_b64=private, context=RATINGS_CONTEXT)
    assert verify(ok, {"k": public}, context=RATINGS_CONTEXT) == {"plugins": {}}


def _voters(*logins):
    return {"pageInfo": {"hasNextPage": False, "endCursor": None},
            "nodes": [{"user": {"login": l, "createdAt": OLD}} for l in logins]}


def test_fetch_finds_marked_discussions_and_opens_missing_ones():
    calls = []

    def gql(query, variables):
        calls.append(query)
        if "createDiscussion" in query:
            assert variables["category"] == "CAT"
            assert "<!-- aiko-plugin:cat -->" in variables["body"]
            return {"createDiscussion": {"discussion": {
                "id": "D2", "number": 9, "url": "u9", "body": variables["body"],
                "category": {"slug": "announcements"}, "comments": {"totalCount": 0},
                "up": _voters(), "down": _voters()}}}
        return {"repository": {
            "id": "R", "discussionCategories": {"nodes": [{"id": "CAT", "slug": "announcements"}]},
            "discussions": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": [
                {"id": "D1", "number": 3, "url": "u3", "body": "<!-- aiko-plugin:dice -->",
                 "category": {"slug": "announcements"}, "comments": {"totalCount": 4},
                 "up": _voters("ann", "bob"), "down": _voters()},
                # Someone else's general discussion with the marker: ignored.
                {"id": "D9", "number": 1, "url": "u1", "body": "<!-- aiko-plugin:dice -->",
                 "category": {"slug": "general"}, "comments": {"totalCount": 0},
                 "up": _voters(*[f"x{i}" for i in range(50)]), "down": _voters()},
            ]}}}

    threads = fetch_threads([listing("dice"), listing("cat")], repo="o/r", create=True, gql=gql)
    assert threads["dice"].number == 3 and len(threads["dice"].up) == 2
    assert threads["dice"].comments == 4
    assert threads["cat"].number == 9
    assert sum("createDiscussion" in q for q in calls) == 1


def test_discussion_body_has_marker_names_and_how_to_vote():
    body = discussion_body(listing("dice"))
    assert body.startswith("<!-- aiko-plugin:dice -->")
    assert "Кубики" in body and "👍" in body and "👎" in body


def test_discussion_body_reads_her_choices_as_hers():
    plugin = listing("dice")
    plugin.plugin["description"]["en"] = "{She|He} rolls dice"
    body = discussion_body(plugin)
    assert "She rolls dice" in body and "{" not in body.split("-->", 1)[1]
