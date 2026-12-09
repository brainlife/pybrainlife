"""walk_derivatives: a BIDS App's derivatives folder to brainlife data objects that point into it."""

import os

import pytest

from brainlife.cli.aimport.bids_walker import to_product, walk_derivatives

# the MRIQC BIDS App's rule (brainlife/bidsapp-mriqc bidsapp.json)
MRIQC = {
    "datatype": "5e56dc330f7fa604cc3cc291",
    "desc": "MRIQC report ({suffix})",
    "tags": ["mriqc"],
    "files": [
        {"id": "index",
         "regex": r"^sub-(?P<sub>[A-Za-z0-9]+)(?:_ses-(?P<ses>[A-Za-z0-9]+))?(?:_[a-z]+-[A-Za-z0-9]+)*"
                  r"_(?P<suffix>T1w|T2w|bold)\.html$"},
        {"id": "html", "template": "sub-{sub}/figures"},
    ],
}

PREPROC_T1W = {
    "datatype": "neuro/anat/t1w",
    "desc": "fMRIPrep T1w ({space})",
    "datatype_tags": ["preprocessed"],
    "files": [
        {"id": "t1",
         "regex": r"^sub-(?P<sub>[^/_]+)/(?:ses-(?P<ses>[^/_]+)/)?anat/[^/]*space-(?P<space>[^_]+)_desc-preproc_T1w\.nii\.gz$"},
        {"id": "mask", "template": "sub-{sub}/anat/sub-{sub}_space-{space}_desc-brain_mask.nii.gz"},
    ],
}


def touch(root, *paths):
    for p in paths:
        path = os.path.join(root, p)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w").close()
    return root


def test_mriqc_reports_become_objects_pointing_into_the_folder(tmp_path):
    root = touch(str(tmp_path), "sub-01_T1w.html", "sub-01_ses-2_task-rest_bold.html", "sub-01/figures/a.svg",
                 "dataset_description.json", "group_T1w.tsv")
    items = {i["dataset"]["desc"]: i for i in walk_derivatives(root, [MRIQC])}
    assert sorted(items) == ["MRIQC report (T1w)", "MRIQC report (bold)"]
    t1 = items["MRIQC report (T1w)"]
    assert t1["files"] == {"index": "sub-01_T1w.html", "html": "sub-01/figures"}   # relative: nothing is copied
    assert t1["dataset"]["meta"] == {"subject": "01"}
    assert t1["dataset"]["tags"] == ["mriqc"]
    bold = items["MRIQC report (bold)"]["dataset"]
    assert bold["meta"] == {"subject": "01", "session": "2", "task": "rest"}
    assert bold["tags"] == ["mriqc", "task-rest"]          # entities as tags, like walk() for raw data


def test_other_files_are_listed_only_when_they_exist(tmp_path):
    root = touch(str(tmp_path), "sub-02_T1w.html")
    (item,) = walk_derivatives(root, [MRIQC])
    assert item["files"] == {"index": "sub-02_T1w.html"}


def test_a_nested_rule_fills_desc_and_templates_from_its_groups(tmp_path):
    root = touch(str(tmp_path),
                 "sub-01/anat/sub-01_space-MNI152NLin2009cAsym_desc-preproc_T1w.nii.gz",
                 "sub-01/anat/sub-01_space-MNI152NLin2009cAsym_desc-brain_mask.nii.gz",
                 "sub-01/anat/sub-01_desc-preproc_T1w.nii.gz")                 # no space: not this rule
    (item,) = walk_derivatives(root, [PREPROC_T1W])
    d = item["dataset"]
    assert d["datatype"] == "neuro/anat/t1w" and d["datatype_tags"] == ["preprocessed"]
    assert d["desc"] == "fMRIPrep T1w (MNI152NLin2009cAsym)"
    assert d["meta"] == {"subject": "01", "space": "MNI152NLin2009cAsym", "desc": "preproc"}
    assert item["files"] == {
        "t1": "sub-01/anat/sub-01_space-MNI152NLin2009cAsym_desc-preproc_T1w.nii.gz",
        "mask": "sub-01/anat/sub-01_space-MNI152NLin2009cAsym_desc-brain_mask.nii.gz"}


def test_a_rule_without_a_subject_group_is_refused(tmp_path):
    rule = dict(MRIQC, files=[{"id": "index", "regex": r"^.*\.html$"}])
    with pytest.raises(ValueError, match="sub"):
        walk_derivatives(str(tmp_path), [rule])


def test_to_product_gives_the_entries_brainlife_registers(tmp_path):
    root = touch(str(tmp_path), "sub-01_T1w.html", "sub-01/figures/a.svg")
    assert to_product(walk_derivatives(root, [MRIQC])) == [{
        "datatype": "5e56dc330f7fa604cc3cc291", "desc": "MRIQC report (T1w)", "datatype_tags": [],
        "tags": ["mriqc"], "meta": {"subject": "01"},
        "files": [{"id": "index", "path": "sub-01_T1w.html"}, {"id": "html", "path": "sub-01/figures"}]}]


def test_an_empty_folder_maps_nothing(tmp_path):
    assert walk_derivatives(str(tmp_path), [MRIQC, PREPROC_T1W]) == []


FS_SUBJECT = {
    "datatype": "freesurfer",
    "desc": "FreeSurfer {dir}",
    "files": [{"id": "output", "folder": True,
               "regex": r"^sourcedata/freesurfer/(?P<dir>sub-(?P<sub>[A-Za-z0-9]+))$"}],
}


def test_primary_regex_can_match_a_folder(tmp_path):
    root = touch(str(tmp_path), "sourcedata/freesurfer/sub-01/mri/aseg.mgz")
    (item,) = walk_derivatives(root, [FS_SUBJECT])
    assert item["files"] == {"output": "sourcedata/freesurfer/sub-01"}
    assert item["dataset"]["meta"] == {"subject": "01"}
    assert item["dataset"]["desc"] == "FreeSurfer sub-01"


def test_fsaverage_folder_is_not_a_subject(tmp_path):
    root = touch(str(tmp_path), "sourcedata/freesurfer/sub-01/mri/aseg.mgz",
                 "sourcedata/freesurfer/fsaverage/surf/lh.white")
    assert len(walk_derivatives(root, [FS_SUBJECT])) == 1


def test_file_rules_do_not_match_folders(tmp_path):
    root = touch(str(tmp_path), "sub-01/anat/x.nii.gz")
    rule = {"datatype": "x", "files": [{"id": "a", "regex": r"^(?P<dir>sub-(?P<sub>[^/]+))(/anat)?$"}]}
    assert walk_derivatives(root, [rule]) == []


SURFACE_PAIR = {
    "datatype": "neuro/surface/mesh",
    "tags": ["smriprep"],
    "files": [{"id": "left", "regex": r"^(?P<dir>sub-(?P<sub>[A-Za-z0-9]+)/anat)/(?P<head>sub-[A-Za-z0-9]+)"
                                     r"_hemi-L_white\.surf\.gii$"},
              {"id": "right", "template": "{dir}/{head}_hemi-R_white.surf.gii"}],
}
PAIR_FILES = ("sub-01/anat/sub-01_hemi-L_white.surf.gii", "sub-01/anat/sub-01_hemi-R_white.surf.gii")


def test_drop_entities_removes_them_from_meta_and_tags(tmp_path):
    root = touch(str(tmp_path), *PAIR_FILES)
    (item,) = walk_derivatives(root, [dict(SURFACE_PAIR, drop_entities=["hemi"])])
    assert item["dataset"]["meta"] == {"subject": "01"}
    assert item["dataset"]["tags"] == ["smriprep"]
    assert item["files"] == {"left": PAIR_FILES[0], "right": PAIR_FILES[1]}


def test_without_drop_entities_the_entities_stay(tmp_path):
    root = touch(str(tmp_path), *PAIR_FILES)
    (item,) = walk_derivatives(root, [SURFACE_PAIR])
    assert item["dataset"]["meta"] == {"subject": "01", "hemi": "L"}
    assert item["dataset"]["tags"] == ["smriprep", "hemi-L"]


def test_drop_entities_leaves_rule_tags_alone(tmp_path):
    root = touch(str(tmp_path), *PAIR_FILES)
    rule = dict(SURFACE_PAIR, tags=["hemi-L"], drop_entities=["hemi"])
    (item,) = walk_derivatives(root, [rule])
    assert item["dataset"]["tags"] == ["hemi-L"]
