#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use super::*;

fn identity(version: &str, digit: char) -> PackIdentity {
    PackIdentity::from_fields(version, &digit.to_string().repeat(64)).unwrap()
}

#[test]
fn pack_identity_rejects_bad_version_or_digest() {
    assert!(PackIdentity::from_fields("../v1", &"a".repeat(64)).is_none());
    assert!(PackIdentity::from_fields("v1", "short").is_none());
    assert!(PackIdentity::from_fields("v1", &"g".repeat(64)).is_none());
}

#[test]
fn pack_identity_normalizes_digest_case() {
    assert_eq!(
        PackIdentity::from_fields("v1", &"A".repeat(64))
            .unwrap()
            .sha256,
        "a".repeat(64)
    );
}

#[test]
fn ready_dev_worker_skips_only_when_verified_identity_matches() {
    let active = identity("v1", 'a');
    let same = identity("v1", 'a');
    let changed = identity("v1", 'b');

    assert!(should_skip_verified_pack_restart(
        true,
        true,
        Some(&active),
        Some(&same)
    ));
    assert!(!should_skip_verified_pack_restart(
        true,
        true,
        Some(&active),
        Some(&changed)
    ));
    assert!(!should_skip_verified_pack_restart(true, true, None, None));
}

#[test]
fn not_ready_worker_never_skips_verification() {
    let current = identity("v1", 'a');
    assert!(!should_skip_verified_pack_restart(
        false,
        true,
        Some(&current),
        Some(&current)
    ));
    assert!(!should_skip_verified_pack_restart(false, true, None, None));
}

#[test]
fn release_worker_skips_only_when_pack_identity_matches() {
    let current = identity("v1", 'a');
    let changed_digest = identity("v1", 'b');
    let changed_version = identity("v2", 'a');
    assert!(should_skip_verified_pack_restart(
        true,
        true,
        Some(&current),
        Some(&current)
    ));
    assert!(!should_skip_verified_pack_restart(
        true,
        true,
        Some(&current),
        Some(&changed_digest)
    ));
    assert!(!should_skip_verified_pack_restart(
        true,
        true,
        Some(&current),
        Some(&changed_version)
    ));
    assert!(!should_skip_verified_pack_restart(
        true,
        false,
        Some(&current),
        None
    ));
    assert!(!should_skip_verified_pack_restart(
        true,
        true,
        None,
        Some(&current)
    ));
}

#[test]
fn intent_to_restart_without_a_verified_pack_identity_is_not_skipped() {
    assert!(!should_skip_verified_pack_restart(true, false, None, None));
}

#[test]
fn replacement_decision_covers_ack_and_identity_outcomes() {
    assert_eq!(
        decide_worker_restart(true, true, false, Some(true)),
        WorkerRestartDecision::ReplaceAfterAck
    );
    assert_eq!(
        decide_worker_restart(true, true, false, Some(false)),
        WorkerRestartDecision::ReplaceAfterAckFailure
    );
    assert_eq!(
        decide_worker_restart(false, false, false, None),
        WorkerRestartDecision::StartCold
    );
    assert_eq!(
        decide_worker_restart(false, false, false, Some(false)),
        WorkerRestartDecision::StartCold,
        "an ACK failure cannot delay cold start when no child exists"
    );
    assert_eq!(
        decide_worker_restart(true, true, true, Some(false)),
        WorkerRestartDecision::SkipMatchingPack
    );
}
