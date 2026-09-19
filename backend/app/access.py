"""The single source of truth for patient-data access (DESIGN.md section 3).

    A therapist may access a patient's data iff they hold an *active* assignment
    (patient_assignments.ended_at IS NULL) to that patient in the same firm.

Every route under /patients/{id}/... and /documents/{id} must go through
`require_patient_access` before doing anything else. Return 404 (not 403) when access is
denied so we do not reveal that a patient ID exists.

OWNER: Backend (Michael). Isolation tests: QA (Joseph).
"""

from uuid import UUID


def require_patient_access(patient_id: UUID) -> None:
    """FastAPI dependency. TODO: resolve current user, check the rule above, else raise 404."""
    raise NotImplementedError("access rule not implemented yet")
