"""Patient-isolation tests (DESIGN.md 11). OWNER: QA (Joseph). These must go green before release.

Plan: seed patients A and B with distinctive canary strings, then as A's therapist verify that
  (a) asking via A never surfaces B's canary,
  (b) direct-ID access to B's patient/documents/chunks/summaries returns 404,
  (c) after a transfer the old therapist loses access and the new one gains it,
  (d) retrieve(patient_A, adversarial query) never returns a B chunk,
  (e) firm-level separation holds across two firms.
"""

import pytest

pytestmark = pytest.mark.skip(reason="needs auth, access rule, and retrieval implemented")


def test_retrieval_never_crosses_patients():
    ...


def test_direct_id_access_to_other_patient_is_404():
    ...


def test_transfer_moves_access():
    ...


def test_firms_are_isolated():
    ...
