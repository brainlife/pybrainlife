"""validate_branch (used by `bl app run --branch`) must see every branch of a repository,
not only GitHub's first page of 30. The GitHub API is mocked; no network is used."""

import pytest

from brainlife.api import utils


class FakeResponse:
    def __init__(self, names, next_url=None):
        self._names = names
        self.links = {"next": {"url": next_url}} if next_url else {}

    def raise_for_status(self):
        pass

    def json(self):
        return [{"name": n} for n in self._names]


def mock_github(monkeypatch, branch_names, page_size):
    """Serve branch_names in pages of page_size, linked with the `Link: rel="next"` header like GitHub."""
    calls = []
    pages = [branch_names[i:i + page_size] for i in range(0, len(branch_names), page_size)] or [[]]

    def fake_get(url, headers=None, params=None):
        calls.append((url, params))
        index = len(calls) - 1
        next_url = f"https://api.github.com/repositories/1/branches?page={index + 2}" if index + 1 < len(pages) else None
        return FakeResponse(pages[index], next_url)

    monkeypatch.setattr(utils.requests, "get", fake_get)
    return calls


# 36 branches, like brainlife/app-cortex-tissue-mapping in issue #25
BRANCHES = [f"b{i}" for i in range(35)] + ["v1.3-snr-input"]


def test_branch_on_a_later_page_is_accepted(monkeypatch):
    calls = mock_github(monkeypatch, BRANCHES, page_size=30)
    utils.validate_branch("brainlife/app-cortex-tissue-mapping", "v1.3-snr-input")
    assert len(calls) == 2


def test_first_request_asks_for_100_per_page(monkeypatch):
    calls = mock_github(monkeypatch, BRANCHES, page_size=100)
    utils.validate_branch("brainlife/app-cortex-tissue-mapping", "b0")
    assert calls[0] == ("https://api.github.com/repos/brainlife/app-cortex-tissue-mapping/branches", {"per_page": 100})
    assert len(calls) == 1


def test_lookup_stops_once_the_branch_is_found(monkeypatch):
    calls = mock_github(monkeypatch, BRANCHES, page_size=10)
    utils.validate_branch("brainlife/app-cortex-tissue-mapping", "b3")
    assert len(calls) == 1


def test_missing_branch_is_rejected_after_all_pages(monkeypatch):
    calls = mock_github(monkeypatch, BRANCHES, page_size=30)
    with pytest.raises(Exception, match="does not exist"):
        utils.validate_branch("brainlife/app-cortex-tissue-mapping", "no-such-branch")
    assert len(calls) == 2
