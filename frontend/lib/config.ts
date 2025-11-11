/**
 * Application configuration
 * Centralized config for blockchain, API, and feature flags
 */

import { WalletAdapterNetwork } from '@solana/wallet-adapter-base';
import { clusterApiUrl, PublicKey } from '@solana/web3.js';

// ============================================================================
// SOLANA NETWORK CONFIGURATION
// ============================================================================

export const SOLANA_NETWORK = (process.env.NEXT_PUBLIC_SOLANA_NETWORK || 'devnet') as WalletAdapterNetwork;

export const SOLANA_CONFIG = {
    network: SOLANA_NETWORK,
    rpcUrl: process.env.NEXT_PUBLIC_SOLANA_RPC_URL || clusterApiUrl(SOLANA_NETWORK),
    commitment: 'confirmed' as const,
};

// ============================================================================
// SOLANA PROGRAM ADDRESSES
// ============================================================================

export const PROGRAM_IDS = {
    CONTRACT_MIND: new PublicKey(
        process.env.NEXT_PUBLIC_PROGRAM_ID || 'CcfwM8PVtK4QSVsDY5ag1ovhZfvR2gozowLBXvxPzupR'
    ),
    // Protocol Config PDA (optional - can be derived)
    PROTOCOL_CONFIG: process.env.NEXT_PUBLIC_PROTOCOL_CONFIG
        ? new PublicKey(process.env.NEXT_PUBLIC_PROTOCOL_CONFIG)
        : null,
};

// ============================================================================
// TOKEN ADDRESSES
// ============================================================================

export const TOKEN_ADDRESSES = {
    // USDC mint address for payments (x402)
    USDC_DEVNET: new PublicKey('EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v'),
    USDC_MAINNET: new PublicKey('EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v'),
    get USDC() {
        return SOLANA_NETWORK === 'mainnet-beta' ? this.USDC_MAINNET : this.USDC_DEVNET;
    },
};

// ============================================================================
// X402 PAYMENT CONFIGURATION
// ============================================================================

export const X402_CONFIG = {
    enabled: process.env.NEXT_PUBLIC_X402_ENABLED !== 'false', // enabled by default
    facilitatorUrl: process.env.NEXT_PUBLIC_X402_FACILITATOR_URL || 'https://facilitator.payai.network',
    paymentToken: TOKEN_ADDRESSES.USDC,
};


// ============================================================================
// API CONFIGURATION
// ============================================================================

export const API_CONFIG = {
    BASE_URL: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000',
    WS_URL: process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000',
    TIMEOUT: 30000, // 30 seconds
};

// ============================================================================
// MOCK/REAL DATA TOGGLE
// ============================================================================

/**
 * Mock Mode Configuration
 * - NEXT_PUBLIC_USE_MOCK=1: Use client-side mocks (localStorage-backed fake data)
 * - NEXT_PUBLIC_USE_MOCK=0: Use real backend APIs and smart contracts
 * - NEXT_PUBLIC_USE_REAL_CHAT=1: Use real backend LLM even when mock mode is enabled
 * - NEXT_PUBLIC_USE_REAL_CHAT=0: Use mock chat responses
 */
export const MOCK_CONFIG = {
    USE_MOCK: process.env.NEXT_PUBLIC_USE_MOCK === '1' || process.env.NEXT_PUBLIC_USE_MOCK === 'true',
    USE_REAL_CHAT: process.env.NEXT_PUBLIC_USE_REAL_CHAT === '1' || process.env.NEXT_PUBLIC_USE_REAL_CHAT === 'true',
};

// ============================================================================
// FEATURE FLAGS
// ============================================================================

export const FEATURES = {
    ENABLE_ANALYTICS: process.env.NEXT_PUBLIC_ENABLE_ANALYTICS === 'true',
    ENABLE_3D: process.env.NEXT_PUBLIC_ENABLE_3D !== 'false', // enabled by default
};

// ============================================================================
// RATE LIMITS
// ============================================================================

export const RATE_LIMITS = {
    CHAT_MESSAGES_PER_MINUTE: 20,
    QUERIES_PER_15_MINUTES: 100,
    AGENT_REGISTRATIONS_PER_HOUR: 10,
};

// ============================================================================
// APP METADATA
// ============================================================================

export const APP_METADATA = {
    name: 'ContractMind',
    title: 'ContractMind - AI-Powered Smart Contract Platform',
    description: 'Deploy conversational AI agents for your Solana smart contracts in minutes. No code required.',
    url: 'https://contractmind.io',
    ogImage: '/og-image.png',
    twitterHandle: '@contractmind',
};

// ============================================================================
// NAVIGATION
// ============================================================================

export const NAV_ITEMS = [
    { label: 'Features', href: '#features' },
    { label: 'How It Works', href: '#how-it-works' },
    { label: 'Documentation', href: '/docs' },
    { label: 'Pricing', href: '#pricing' },
];

export const DASHBOARD_NAV = [
    { label: 'Overview', href: '/dashboard', icon: 'LayoutDashboard' },
    { label: 'Agents', href: '/dashboard/agents', icon: 'Bot' },
    { label: 'Analytics', href: '/dashboard/analytics', icon: 'BarChart3' },
    { label: 'Settings', href: '/dashboard/settings', icon: 'Settings' },
];
