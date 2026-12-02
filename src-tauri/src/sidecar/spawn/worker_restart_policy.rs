//! Pure policy for ignoring duplicate pack-verification start signals.

#[derive(Clone, Debug, PartialEq, Eq)]
pub(crate) struct PackIdentity {
    pub(crate) version: String,
    pub(crate) sha256: String,
}

impl PackIdentity {
    pub(crate) fn from_fields(version: &str, sha256: &str) -> Option<Self> {
        let mut chars = version.chars();
        if !matches!(chars.next(), Some(first) if first.is_ascii_alphanumeric())
            || !chars.all(|ch| ch.is_ascii_alphanumeric() || matches!(ch, '.' | '_' | '-'))
            || sha256.len() != 64
            || !sha256.bytes().all(|byte| byte.is_ascii_hexdigit())
        {
            return None;
        }

        Some(Self {
            version: version.to_owned(),
            sha256: sha256.to_ascii_lowercase(),
        })
    }
}

/// Skip a verified-pack restart only when the ready worker already matches
/// the installed pack. Dev workers run from source, so pack verification
/// cannot change their executable and never needs a replacement.
pub(crate) fn should_skip_verified_pack_restart(
    handshake_complete: bool,
    verified_identity_present: bool,
    dev_mode: bool,
    active_pack: Option<&PackIdentity>,
    installed_pack: Option<&PackIdentity>,
) -> bool {
    if !handshake_complete || !verified_identity_present {
        return false;
    }
    if dev_mode {
        return true;
    }
    matches!((active_pack, installed_pack), (Some(active), Some(installed)) if active == installed)
}

#[cfg(test)]
#[path = "worker_restart_policy_tests.rs"]
mod worker_restart_policy_tests;
