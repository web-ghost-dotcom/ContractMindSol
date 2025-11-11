/// Maximum length for agent name
pub const MAX_NAME_LENGTH: usize = 50;

/// Maximum length for agent description
pub const MAX_DESCRIPTION_LENGTH: usize = 200;

/// Maximum length for query type
pub const MAX_QUERY_TYPE_LENGTH: usize = 50;

/// Maximum length for payment signature
pub const MAX_SIGNATURE_LENGTH: usize = 100;

/// Seed for protocol config PDA
pub const PROTOCOL_CONFIG_SEED: &[u8] = b"protocol_config";

/// Seed for agent account PDA
pub const AGENT_SEED: &[u8] = b"agent";

/// Seed for query record PDA
pub const QUERY_RECORD_SEED: &[u8] = b"query_record";

/// Default revenue split (70% agent, 20% platform, 10% LLM provider)
pub const DEFAULT_AGENT_SHARE: u8 = 70;
pub const DEFAULT_PLATFORM_SHARE: u8 = 20;
pub const DEFAULT_LLM_PROVIDER_SHARE: u8 = 10;
