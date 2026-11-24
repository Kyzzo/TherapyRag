"""
Makes someone an admin (admins can invite therapists and change AI settings).

Run from the backend folder:
    python -m scripts.make_admin someone@example.com          # make admin
    python -m scripts.make_admin someone@example.com --remove # back to a normal therapist

If no therapist has that email yet, an admin INVITATION is created instead: when that person signs
up with the email, their account starts as an admin.
"""

import argparse

from sqlalchemy import func, select

from app.database import SessionLocal
from app.migrations import run_migrations
from app.models import Invitation, Therapist


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("email")
    parser.add_argument("--remove", action="store_true", help="make them a normal therapist again")
    args = parser.parse_args()
    email = args.email.strip().lower()
    role = "therapist" if args.remove else "admin"

    run_migrations()  # adds the invitations table if this database predates it
    with SessionLocal() as db:
        therapist = db.scalar(select(Therapist).where(func.lower(Therapist.email) == email))
        if therapist:
            therapist.role = role
            db.commit()
            print(f"{therapist.name} <{email}> is now: {role}")
            return
        if args.remove:
            print(f"No therapist with email {email}.")
            return
        # Nobody to promote yet: invite them as an admin. invited_by needs a therapist; use the first one.
        first = db.scalar(select(Therapist).order_by(Therapist.therapist_id))
        if first is None:
            print("No therapists exist yet. Run the seed script first: python -m scripts.seed_demo_data")
            return
        db.add(Invitation(email=email, role="admin", invited_by=first.therapist_id))
        db.commit()
        print(f"No account for {email} yet. Created an ADMIN invitation: sign up with that email to get admin access.")


if __name__ == "__main__":
    main()
