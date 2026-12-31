import httpx
import pytest

from prism.audits import method, numbers, references, statistics
from prism.engine import run_audit
from prism.parsing import parse
from sample import SAMPLE_EN


def doc(body: str, abstract: str = "A study.", section: str = "Results"):
    return parse("t.md", f"# T\n\nAbstract\n\n{abstract}\n\n{section}\n\n{body}\n".encode())


def rules(findings):
    return [f["rule"] for f in findings]


@pytest.mark.parametrize("text,bad", [
    ("Of these, 45 of 120 (37.5%) passed.", False), ("Of these, 45 of 120 (38%) passed.", False),
    ("Of these, 45/120 (35.7%) passed.", True), ("In total 33.3% (1/3) passed.", False),
    ("We saw 2/3 (66.6%) pass.", False), ("We saw 130/120 (108.3%) pass.", True),
    ("A total of 1,500 of 2,000 (75%) agreed.", False),
])
def test_percentages_with_rounding(text, bad):
    assert bool(numbers.check_percentages(doc(text))) is bad


def test_indonesian_decimal_comma():
    d = parse("t.md", "# Studi\n\nAbstrak\n\nPenelitian ini untuk menguji hasil yang dilakukan dengan siswa.\n\nHasil\n\nSebanyak 45 dari 120 (35,7%) siswa lulus dan hasil ini menunjukkan bahwa dengan t(48) = 1,20, p = 0,001.\n".encode())
    assert d.language == "id"
    assert rules(numbers.check_percentages(d)) == ["percentage_mismatch"]
    found, checks = statistics.run(d)
    assert checks and "p_value_mismatch" in rules(found)


def test_subgroups_and_splits():
    assert rules(numbers.check_groups(doc("We had 100 students, 60 male and 40 female."))) == []
    assert rules(numbers.check_groups(doc("We had 100 students, 60 male and 30 female."))) == ["subgroup_total"]
    assert rules(numbers.check_groups(doc("The 1000 images were split into training (n = 700), validation (n = 150) and testing (n = 100)."))) == ["subgroup_total"]
    assert rules(numbers.check_groups(doc("The 1000 images were split: 80% for training and 20% for testing."))) == []


def test_table_total_and_ci_and_f1():
    d = doc("| Group | n |\n|---|---|\n| A | 10 |\n| B | 12 |\n| Total | 25 |")
    assert rules(numbers.check_table_totals(d)) == ["table_total"]
    assert rules(numbers.check_intervals(doc("Mean difference 0.50 (95% CI: -0.10, 0.90)."))) == []
    assert rules(numbers.check_intervals(doc("Mean difference 1.50 (95% CI: 0.10 to 0.90)."))) == ["ci_excludes_estimate"]
    assert rules(numbers.check_f1(doc("Precision was 0.80, recall was 0.80 and F1 was 0.90."))) == ["f1_inconsistent"]
    assert rules(numbers.check_f1(doc("Precision was 80%, recall was 80% and F1 was 80%."))) == []


def test_abstract_values_accept_rounding_and_scale():
    ok = doc("The accuracy was 0.9518 on test data. Runtime was 3 seconds and 4 folds were used over 5 runs.", "The model reached an accuracy of 95.2%.")
    assert numbers.check_abstract(ok) == []


@pytest.mark.parametrize("report,expected", [
    ("t(28) = 2.20, p = .036", None), ("t(28) = 2.20, p < .05", None), ("F(2, 147) = 5.10, p = .007", None),
    ("χ²(1) = 3.84, p = .050", None), ("r(48) = .30, p = .034", None), ("z = 1.96, p = .05", None),
    ("t(28) = 1.20, p < .05", "critical"), ("t(28) = 2.20, p = .36", "critical"),
    ("t(28) = 2.20, p = .020", "moderate"), ("t(28) = 2.20, p = .018", "moderate"),
])
def test_p_recomputation(report, expected):
    found, checks = statistics.run(doc(f"The effect size was d = 0.5 ({report})."))
    assert len(checks) == 1
    got = [f["severity"] for f in found if f["rule"] == "p_value_mismatch"]
    assert got == ([] if expected is None else [expected])


def test_statistics_never_invents_and_flags_limits():
    found, checks = statistics.run(doc("Groups differed (p = .03). Another p = 0.000."))
    assert checks == [] and {"p_unverifiable", "p_zero", "no_effect_size"} <= set(rules(found))


def test_leakage_not_flagged_when_done_within_folds():
    d = doc("We used cross-validation. Features were standardized within each training fold.", section="Methods")
    assert not [f for f in method.run(d, "machine_learning")[0] if f["rule"].startswith("leakage")]


def test_qualitative_gets_no_quantitative_criteria():
    d = doc("We interviewed informants selected by purposive sampling and used thematic analysis.", section="Methods")
    keys = {c["key"] for c in method.run(d, "qualitative")[1]}
    assert "sample_size" in keys and "split" not in keys and "measurement" not in keys


def test_doi_normalisation():
    assert references.normalize_doi("https://doi.org/10.1038/NATURE14539.") == "10.1038/nature14539"
    assert references.normalize_doi("doi: 10.1016/S0140-6736(20)30183-5)") == "10.1016/s0140-6736(20)30183-5"


def test_full_audit_finds_planted_errors(client_factory):
    r = run_audit(parse("s.md", SAMPLE_EN.encode()), {"profile": "machine_learning", "online": True}, client_factory())
    got = set(rules(r["findings"]))
    assert {"p_value_mismatch", "sample_size_conflict", "abstract_metric_table", "citation_without_entry", "subgroup_total",
            "percentage_mismatch", "ci_excludes_estimate", "status_retraction", "doi_not_registered", "uncited_reference",
            "leakage_scale", "leakage_fs"} <= got
    for f in r["findings"]:  # standard schema and verifiable excerpts
        assert f["id"] and f["method"]["en"] and f["method"]["id"] and f["action"]["id"]
        assert not (f["severity"] == "critical" and f["verification"] == "candidate")
    d = parse("s.md", SAMPLE_EN.encode())
    blocks = {b.id: b for b in d.blocks}
    for f in r["findings"]:
        if f["location"]:
            loc = f["location"]
            assert blocks[loc["block_id"]].text[loc["start"]:loc["end"]] == f["excerpt"]
    assert len({f["fingerprint"] for f in r["findings"]}) == len(r["findings"])


def test_offline_says_dois_were_not_checked():
    r = run_audit(parse("s.md", SAMPLE_EN.encode()), {"audit_type": "reference"})
    cov = r["coverage"][0]
    assert cov["status"] == "partial" and "NOT checked" in cov["note"]["en"]
    assert all(e["status"] == "not_checked" for e in r["references"])


def test_service_outage_is_not_reported_as_bad_reference(client_factory):
    def down(_):
        raise httpx.ConnectError("offline")
    r = run_audit(parse("s.md", SAMPLE_EN.encode()), {"audit_type": "reference", "online": True}, client_factory(down))
    assert "doi_not_registered" not in rules(r["findings"]) and "lookup_failed" in rules(r["findings"])
    assert r["coverage"][0]["status"] == "partial"


def test_unmatched_reference_is_not_called_fabricated(client_factory):
    d = doc("See [1].\n\nReferences\n\n[1] Sari, D. (2021). Laporan internal tentang literasi digital di sekolah. Dinas Pendidikan.")
    r = run_audit(d, {"audit_type": "reference", "online": True}, client_factory())
    f = next(x for x in r["findings"] if x["rule"] == "unresolved_reference")
    assert f["severity"] == "info" and f["verification"] == "insufficient" and "does not mean" in f["issue"]["en"]


def test_doi_title_mismatch_and_retraction_context(client_factory):
    d = doc("The retracted study [1] is discussed. Another [2].\n\nReferences\n\n"
            "[1] Sudheesh Kumar, P. T. (2012). Flexible and microporous chitosan hydrogel/nano ZnO composite bandages for wound dressing: in vitro and in vivo evaluation. https://doi.org/10.1021/am300292v\n"
            "[2] Smith, A. (2015). Quantum gardening for urban planners. https://doi.org/10.1038/nature14539")
    r = run_audit(d, {"audit_type": "reference", "online": True}, client_factory())
    by = {f["rule"]: f for f in r["findings"]}
    assert by["status_retraction"]["severity"] == "info"
    assert by["doi_title_mismatch"]["verification"] == "external"
