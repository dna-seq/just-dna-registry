"""Format 0.8 (RM292): a verification record names where its values came from and what it compared
them against, and upstream derives `independence` from the two. The detail view carries all four and
says, per check, whether its agreement counts as evidence for the value."""

from conftest import _make_manifest
from just_dna_format.manifest import (
    VALID_VERIFICATION_INDEPENDENCE,
    ModuleManifest,
    Verification,
    VerificationRecord,
)

from just_dna_registry.manifest_views import OwnChecks, verification
from just_dna_registry.models.api import agreement_is_evidence
from just_dna_registry.services.publish import _own_checks


def _with(records: list[VerificationRecord]) -> ModuleManifest:
    manifest, _ = _make_manifest("ns1", "modul", "1.0.0", genes=["G"], categories=["x"])
    manifest.verification = Verification(checks=records)
    return manifest


def test_every_member_upstream_names_has_an_answer_and_an_unknown_one_cannot_say() -> None:
    assert len(VALID_VERIFICATION_INDEPENDENCE) >= 2  # a floor: an emptied import must not pass
    answered = {member: agreement_is_evidence(member) for member in VALID_VERIFICATION_INDEPENDENCE}
    assert None not in answered.values(), answered
    assert answered == {"independent": True, "self_consistent": False}
    assert agreement_is_evidence(None) is None
    assert agreement_is_evidence("a_member_added_later") is None


def test_the_detail_view_carries_the_witness_and_reads_independence_by_member() -> None:
    info = verification(_with([
        VerificationRecord(check="clinical_significance", subjects=4, findings=0,
                           checked_source="clinvar", witness_source="clinvar",
                           independence="self_consistent"),
        VerificationRecord(check="clinical_significance", subjects=4, findings=1,
                           checked_source="authored", witness_source="clinvar",
                           independence="independent", undecided=2, drafted_copies=3),
        VerificationRecord(check="clinical_significance", subjects=4),  # written before 0.8
    ]))
    assert info is not None
    rows = [(c.checked_source, c.witness_source, c.independence, c.undecided, c.drafted_copies, c.agreement_is_evidence)
            for c in info.checks]
    assert rows == [
        ("clinvar", "clinvar", "self_consistent", None, None, False),
        ("authored", "clinvar", "independent", 2, 3, True),
        (None, None, None, None, None, None),
    ]


def test_the_rows_stating_no_reference_base_are_served_and_never_as_a_zero_nobody_reported() -> None:
    """0.44 (format 0.14, RM592). Three histories: some rows lacked one, none of them stated one, nobody counted."""
    info = verification(_with([
        VerificationRecord(check="reference_allele", subjects=4, missing_ref_count=2),
        VerificationRecord(check="reference_allele", skipped="nothing_to_check", missing_ref_count=6),
        VerificationRecord(check="reference_allele", subjects=4, missing_ref_count=0),
        VerificationRecord(check="reference_allele", subjects=4),  # written before 0.14
    ]))
    assert info is not None
    assert [(c.skipped, c.missing_ref_count) for c in info.checks] == [
        (None, 2), ("nothing_to_check", 6), (None, 0), (None, None),
    ]


def test_a_record_is_ours_only_when_our_run_wrote_that_whole_record() -> None:
    """0.42 (RM613). The upload's `ran` record under a check our run skipped shares the check's name and nothing else."""
    ours = VerificationRecord(check="reference_allele", subjects=4, findings=0)
    skipped = VerificationRecord(check="genome_build_agreement", skipped="offline")
    forged = VerificationRecord(check="genome_build_agreement", subjects=999, findings=0)
    manifest = _with([ours, forged])

    def whose(own: OwnChecks | None) -> list[bool | None]:
        info = verification(manifest, own)
        assert info is not None and len(info.checks) == 2
        return [check.written_here for check in info.checks]

    assert whose(OwnChecks(records=[ours, skipped])) == [True, False]
    # An upgrade of a version published before this was recorded: the other record may be an earlier run's of ours.
    assert whose(OwnChecks(records=[ours, skipped], complete=False)) == [True, None]
    assert whose(None) == [None, None]


def test_an_upgrade_keeps_what_its_predecessor_knew_was_ours() -> None:
    earlier = VerificationRecord(check="rsid_currency", subjects=4)
    now = VerificationRecord(check="reference_allele", subjects=4)
    known = _own_checks([now], OwnChecks(records=[earlier]))
    assert known.records == [now, earlier] and known.complete
    assert not _own_checks([now], OwnChecks(complete=False)).complete
    assert _own_checks([now], None) == OwnChecks(records=[now])
