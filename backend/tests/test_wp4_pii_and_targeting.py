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
    """Verifies Aadhaar detection across formats (spaced, hyphenated, continuous) and masking."""
    samples = [
        "Customer Aadhaar is 5432 1098 7654 in KYC document",
        "Aadhaar: 9876-5432-1098 attached",
        "Record identifier 123456789012 for user",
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
        assert "5432 1098 7654" not in sanitized
        assert "9876-5432-1098" not in sanitized
        assert "123456789012" not in sanitized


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
            "aadhaar": "9988 7766 5544",
            "phone": "+91 9123456780",
        },
        "records": [
            {"notes": "Identity confirmed via PAN BNZPS1234K"}
        ],
    }

    clean = sanitize_data(payload)
    assert clean["user"]["pan"] != "BNZPS1234K"
    assert "...***..." in clean["user"]["pan"]
    assert clean["user"]["aadhaar"] != "9988 7766 5544"
    assert "...***..." in clean["user"]["aadhaar"]
    assert clean["user"]["phone"] != "+91 9123456780"
    assert "...***..." in clean["user"]["phone"]
    assert "BNZPS1234K" not in clean["records"][0]["notes"]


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
