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
fn ready_dev_worker_ignores_pack_verification() {
    assert!(should_skip_verified_pack_restart(
        true, true, true, None, None
    ));
}

#[test]
fn not_ready_worker_never_skips_verification() {
    assert!(!should_skip_verified_pack_restart(
        false, true, true, None, None
    ));
    assert!(!should_skip_verified_pack_restart(
        false, true, false, None, None
    ));
}

#[test]
fn release_worker_skips_only_when_pack_identity_matches() {
    let current = identity("v1", 'a');
    let changed_digest = identity("v1", 'b');
    let changed_version = identity("v2", 'a');
    assert!(should_skip_verified_pack_restart(
        true,
        true,
        false,
        Some(&current),
        Some(&current)
    ));
    assert!(!should_skip_verified_pack_restart(
        true,
        true,
        false,
        Some(&current),
        Some(&changed_digest)
    ));
    assert!(!should_skip_verified_pack_restart(
        true,
        true,
        false,
        Some(&current),
        Some(&changed_version)
    ));
    assert!(!should_skip_verified_pack_restart(
        true,
        false,
        false,
        Some(&current),
        None
    ));
    assert!(!should_skip_verified_pack_restart(
        true,
        true,
        false,
        None,
        Some(&current)
    ));
}

#[test]
fn intent_to_restart_without_a_verified_pack_identity_is_not_skipped() {
    assert!(!should_skip_verified_pack_restart(
        true, false, false, None, None
    ));
}
