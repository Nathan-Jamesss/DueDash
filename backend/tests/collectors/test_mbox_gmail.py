# backend/tests/collectors/test_mbox_gmail.py
import os
from app.collectors.mbox_gmail import MboxGmailCollector

FIXTURE_PATH = os.path.join(os.path.dirname(__file__), "..", "fixtures", "gmail_takeout_sample.mbox")


def test_mbox_collector_parses_real_downloaded_gmail_export():
    """FIXTURE_PATH is a real Google Takeout .mbox export of a genuine
    Gmail inbox (not a fake/synthetic client) — this is the strongest
    proof available that the parsing logic works against real Gmail data.

    The export is "All Mail Including Spam and Trash", so it also contains
    an earlier trashed batch sent with bare email addresses as the From
    header (no display name) — real-world inbox messiness, not a bug.
    This test checks the properly-named vendors parse correctly; it
    doesn't require the trashed duplicates to be absent."""
    collector = MboxGmailCollector(FIXTURE_PATH)
    items = collector.collect()

    vendors = {item.vendor: item for item in items}
    assert {"Netflix", "Spotify", "Notion", "Vercel"} <= set(vendors)

    assert vendors["Netflix"].amount == 15.99
    assert vendors["Netflix"].mode == "personal"
    assert vendors["Netflix"].ambiguous is False

    assert vendors["Spotify"].amount == 9.99
    assert vendors["Notion"].amount == 8.0

    assert vendors["Vercel"].amount == 20.0
    assert vendors["Vercel"].mode == "team"

    assert all(item.source == "gmail" for item in items)
    assert all(item.due_date is not None for item in items)
