from __future__ import annotations

from redactknife.core import load_demo_log, restore_text, scrub_text


def test_scrub_and_restore_roundtrip() -> None:
    raw = load_demo_log()
    cleaned, mapping, stats = scrub_text(raw, mode="token")
    assert "john.doe@acme-corp.com" not in cleaned
    assert "sk-proj-abc1234567890xyz9876543210" not in cleaned
    assert "7707083893" not in cleaned
    assert "112-233-445 95" not in cleaned
    assert "884920112" in cleaned  # Order ID must NOT be flagged
    assert stats.get("EMAIL", 0) == 2
    assert stats.get("CARD", 0) == 1
    assert stats.get("INN", 0) == 1
    assert stats.get("SNILS", 0) == 1

    restored = restore_text(cleaned, mapping)
    assert restored == raw


def test_existing_mapping_counters_do_not_collide() -> None:
    _, m1, _ = scrub_text("first@example.com", mode="token")
    c2, m2, _ = scrub_text("second@example.com", mode="token", existing_mapping=m1)
    assert "[EMAIL_001]" in m2
    assert "[EMAIL_002]" in m2
    assert c2 == "[EMAIL_002]"
