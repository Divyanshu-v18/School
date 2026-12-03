"""Settle eligible fee credits in the configured school's database."""

from routers.fees import reconcile

if __name__ == "__main__":
    result = reconcile()
    print(
        f"Processed {result['processed']} student-years; held {len(result['held'])} for review."
    )
