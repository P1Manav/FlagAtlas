"""WP4 Targeting and PII Radar Expansion Tests.

Verifies:
1. Leak Radar accurately detects India-relevant PII:
   - Aadhaar (12-digit with spaces, hyphens, or continuous)
   - PAN (Permanent Account Number format ABCDE1234F)
   - Indian mobile (+91 / 10-digit mobile)
2. Leak Radar correctly masks Indian PII without leaking cleartext credentials.
3. Targeting analyzer and router label audience source explicitly ("live Flagsmith identities" vs "seeded synthetic identities").
4. If no identities are available, targeting analyzer returns empty audience breakdown without fabricating a distribution.
"""

from __future__ import annotations

import pytest

from app.analyzers.leak_radar import (
    PII_PATTERNS,
    mask_secret,
    sanitize_data,
    sanitize_text,
    scan_for_leaks,
)
from app.analyzers.targeting_analyzer import analyze_segment_targeting


def test_aadhaar_pattern_detection_and_masking() -> None:
    """Verifies Aadhaar detection across formats (spaced, hyphenated, continuous with context) and masking."""
    samples = [
        "Customer Aadhaar is 5432 1098 7652 in KYC document",
        "Aadhaar: 9876-5432-1096 attached",
        "Customer KYC Aadhaar UID 234567890124 on record",
    ]

    for sample in samples:
        findings = scan_for_leaks(sample, context_label="test_kyc")
        aadhaar_findings = [f for f in findings if f["type"] == "aadhaar"]
        assert len(aadhaar_findings) >= 1, f"Failed to detect Aadhaar in: {sample}"
        assert aadhaar_findings[0]["category"] == "pii"
        assert aadhaar_findings[0]["severity"] == "high"
        # Verify cleartext is masked
        assert "...***..." in aadhaar_findings[0]["matched"]

        # Verify sanitize_text replaces cleartext
        sanitized = sanitize_text(sample)
        assert "...***..." in sanitized
        assert "5432 1098 7652" not in sanitized
        assert "9876-5432-1096" not in sanitized
        assert "234567890124" not in sanitized


def test_pan_pattern_detection_and_masking() -> None:
    """Verifies Indian PAN number (ABCDE1234F) detection and masking."""
    text = "Taxpayer PAN number is ABCDE1234F on file."
    findings = scan_for_leaks(text, context_label="tax_record")
    pan_findings = [f for f in findings if f["type"] == "pan"]
    assert len(pan_findings) == 1
    assert pan_findings[0]["category"] == "pii"
    assert "...***..." in pan_findings[0]["matched"]

    sanitized = sanitize_text(text)
    assert "ABCDE1234F" not in sanitized
    assert "...***..." in sanitized


def test_indian_mobile_detection_and_masking() -> None:
    """Verifies Indian mobile (+91 prefix and 10-digit mobile) detection and masking."""
    samples = [
        "Primary contact: +91 9876543210 for emergency alerts",
        "Alternate phone: +91-8765432109",
    ]
    for sample in samples:
        findings = scan_for_leaks(sample, context_label="contact")
        mobile_findings = [f for f in findings if f["type"] == "in_mobile"]
        assert len(mobile_findings) >= 1, f"Failed to detect Indian mobile in: {sample}"
        assert "...***..." in mobile_findings[0]["matched"]

        sanitized = sanitize_text(sample)
        assert "9876543210" not in sanitized
        assert "8765432109" not in sanitized
        assert "...***..." in sanitized


def test_sanitize_data_recursively_masks_indian_pii() -> None:
    """Verifies recursive sanitization of nested dictionaries and lists containing Indian PII."""
    payload = {
        "user": {
            "name": "Aarav Sharma",
            "pan": "BNZPS1234K",
            "aadhaar": "9988 7766 5548",
            "phone": "+91 9123456780",
        },
        "records": [
            {"notes": "Identity confirmed via PAN BNZPS1234K"}
        ],
    }

    clean = sanitize_data(payload)
    assert clean["user"]["pan"] != "BNZPS1234K"
    assert "...***..." in clean["user"]["pan"]
    assert clean["user"]["aadhaar"] != "9988 7766 5548"
    assert "...***..." in clean["user"]["aadhaar"]
    assert clean["user"]["phone"] != "+91 9123456780"
    assert "...***..." in clean["user"]["phone"]
    assert "BNZPS1234K" not in clean["records"][0]["notes"]


def test_pii_false_positives_elimination() -> None:
    """Verifies timestamps, order IDs, UUID fragments, and bare numbers without context are NOT flagged as PII."""
    false_positives = [
        # Unix timestamp (seconds - 10 digits)
        "Event logged at timestamp 1732860000 in metrics pipeline",
        # Epoch millisecond timestamp (12 digits)
        "Transaction created_at_ms: 173286123456",
        # E-commerce order ID (10 digits starting with 9)
        "Order order_id: 9876543210 shipped via courier",
        # Database sequence / transaction ID (12 digits)
        "Database sequence tx_seq_849201928374 completed",
        # UUID fragments containing 10 or 12 digit substrings
        "Task correlation_id c30ac632-9876543210-4f88-bc11-234567890123 handled",
        # Bare 12-digit number without Aadhaar context (even if checksum happened to be valid)
        "Processed item batch 234567890120 in inventory sync",
        # Aadhaar candidate with invalid Verhoeff checksum
        "Customer Aadhaar is 5432 1098 7654 in KYC document",
        # Bare 10-digit number without mobile context
        "SKU reference 9876543210 in warehouse catalog",
    ]

    for sample in false_positives:
        findings = scan_for_leaks(sample, context_label="system_log")
        pii_findings = [f for f in findings if f["category"] == "pii"]
        assert len(pii_findings) == 0, f"False positive PII detected in: '{sample}' -> {pii_findings}"

        # Ensure text is not inadvertently corrupted by masking
        sanitized = sanitize_text(sample, context_label="system_log")
        assert sanitized == sample, f"Sanitization mutated non-PII text: '{sample}' -> '{sanitized}'"


def test_pii_true_positives_detection_and_masking() -> None:
    """Verifies authentic PII (valid Aadhaar, PAN, formatted mobile, contextual mobile) IS detected and masked."""
    true_positives = [
        ("Valid spaced Aadhaar", "Customer Aadhaar 5432 1098 7652 verified", "aadhaar"),
        ("Valid hyphenated Aadhaar", "Aadhaar: 9876-5432-1096 on file", "aadhaar"),
        ("Valid bare Aadhaar with context", "UIDAI Aadhaar citizen 234567890124 recorded", "aadhaar"),
        ("Valid PAN", "Taxpayer PAN is BNZPS1234K", "pan"),
        ("Valid mobile with +91", "Alert sent to +91 9876543210", "in_mobile"),
        ("Valid mobile with hyphens", "Support contact 98765-43210", "in_mobile"),
        ("Valid bare mobile with context", "Customer contact mobile: 9876543210", "in_mobile"),
    ]

    for label, text, expected_type in true_positives:
        findings = scan_for_leaks(text, context_label="kyc_audit")
        matching = [f for f in findings if f["type"] == expected_type]
        assert len(matching) >= 1, f"Expected {expected_type} for '{label}', got: {findings}"
        sanitized = sanitize_text(text, context_label="kyc_audit")
        assert "...***..." in sanitized


def test_targeting_audience_source_explicit_labeling() -> None:
    """Verifies targeting analyzer explicitly distinguishes 'live Flagsmith identities' vs 'seeded synthetic identities'."""
    segments = [
        {
            "id": 1,
            "name": "VIP Customers",
            "rules": [
                {
                    "type": "ALL",
                    "conditions": [{"property": "tier", "operator": "EQUAL", "value": "vip"}],
                }
            ],
        }
    ]

    identities_sample = [
        {"identifier": "user_1", "traits": [{"trait_key": "tier", "trait_value": "vip"}]},
        {"identifier": "user_2", "traits": [{"trait_key": "tier", "trait_value": "standard"}]},
    ]

    # Case 1: Live Flagsmith identities
    res_live = analyze_segment_targeting(segments=segments, identities=identities_sample, source="flagsmith")
    assert res_live["data_source"] == "flagsmith"
    assert res_live["audience_source_label"] == "live Flagsmith identities"
    assert res_live["live_identities_count"] == 2
    assert res_live["synthetic_identities_count"] == 0
    assert len(res_live["audience_breakdown"]) > 0

    # Case 2: Seeded synthetic identities
    res_synth = analyze_segment_targeting(segments=segments, identities=identities_sample, source="synthetic")
    assert res_synth["data_source"] == "synthetic"
    assert res_synth["audience_source_label"] == "seeded synthetic identities"
    assert res_synth["live_identities_count"] == 0
    assert res_synth["synthetic_identities_count"] == 2

    # Case 3: Empty identities (zero data) - must not fabricate a distribution
    res_empty = analyze_segment_targeting(segments=segments, identities=[])
    assert res_empty["data_source"] == "none"
    assert res_empty["live_identities_count"] == 0
    assert res_empty["synthetic_identities_count"] == 0
    assert res_empty["audience_breakdown"] == []
    assert res_empty["total_sample_identities"] == 0
