"""bl datatype query: standards, governance and the Apps count (warehouse-next datatype fields), against a local stub."""

import argparse
import json

import pytest

from brainlife.api import api as bl_api
from brainlife.api.datatype import datatype_query
from brainlife.cli import datatype as datatype_cmd
from tests.aimport_support import Stub

T1W = {
    "_id": "58c33bcee13a50849b25879a", "name": "neuro/anat/t1w", "desc": "T1-weighted anatomical MRI.",
    "files": [{"_id": "f1", "id": "t1", "filename": "t1.nii.gz", "required": True}],
    "standards": [{"name": "BIDS", "relation": "equivalent"}, {"name": "NIfTI", "relation": "format"}],
    "governance": {"tier": 3, "tier_label": "directly identifiable or traceable",
                   "tier_conditions": ["Tier 2 once defaced and header-scrubbed"],
                   "identifiability": {"class": "IDENTIFIABLE", "label": "Raw structural MRI or CT",
                                       "url": "https://brainimagingprivacy.github.io/consensus.html#raw-structural"},
                   "metadata_check": {"tool": "metaprivBIDS", "applies": False}},
    "apps": {"input": 180, "output": 59},
}
OLD = {"_id": "5f0000000000000000000002", "name": "neuro/old", "desc": "", "files": []}   # before the catalog push


@pytest.fixture
def server(monkeypatch):
    seen = []

    def handler(req):
        if req["method"] == "GET" and req["path"] == "/warehouse/datatype":
            seen.append(req["query"])
            return 200, {}, {"datatypes": [dict(T1W), dict(OLD)], "count": 2}
        return None

    stub = Stub(handler)
    monkeypatch.setitem(bl_api.services, "warehouse", stub.base + "/warehouse")
    monkeypatch.setattr(bl_api, "auth", "tok")
    monkeypatch.setattr(datatype_cmd, "ensure_auth", lambda: None)
    yield seen
    stub.close()


def run(**kw):
    base = dict(subcommand="query", id=None, query=None, skip=None, limit=None, json=False, tier=None, standard=None)
    return datatype_cmd.run(argparse.Namespace(**dict(base, **kw)))


def test_the_fields_are_attributes_and_absent_ones_are_none(server):
    t1w, old = datatype_query(apps_count=True)
    assert t1w.standards[0] == {"name": "BIDS", "relation": "equivalent"}
    assert t1w.governance["tier"] == 3 and t1w.apps == {"input": 180, "output": 59}
    assert (old.standards, old.governance, old.apps) == (None, None, None)
    assert server[0]["apps"] == "count"


def test_tier_and_standard_filter_on_the_server(server):
    datatype_query(tier=3, standard="BIDS")
    find = json.loads(server[0]["find"])
    assert find == {"governance.tier": 3, "standards.name": "BIDS"}
    assert "apps" not in server[0]


def test_query_prints_standard_governance_and_apps(server, capsys):
    assert run() == 0
    out = capsys.readouterr().out
    assert "Standard: BIDS (equivalent) · NIfTI" in out
    assert "Governance: Tier 3, directly identifiable or traceable (default)" in out
    assert "  Condition: Tier 2 once defaced and header-scrubbed" in out
    assert "  Identifiability: IDENTIFIABLE (Raw structural MRI or CT); expert consensus, not an MDTAA tier" in out
    assert "Apps: input to 180 · output of 59" in out
    old = out.split("Name: neuro/old")[1]
    assert "Standard:" not in old and "Governance:" not in old     # not recorded yet: nothing printed
    assert json.loads(server[0]["find"]) == {} and server[0]["apps"] == "count"


def test_query_json_prints_the_records(server, capsys):
    assert run(json=True, tier=3) == 0
    records = json.loads(capsys.readouterr().out)
    assert records[0]["name"] == "neuro/anat/t1w" and records[0]["governance"]["tier"] == 3
    assert records[0]["apps"] == {"input": 180, "output": 59} and records[0]["files"][0]["field"] == "t1"
    assert records[1]["governance"] is None
