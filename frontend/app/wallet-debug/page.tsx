/**
 * Wallet Debug Page
 * 
 * Debug page to check wallet connection state
 */

'use client';

import { useWallet } from '@solana/wallet-adapter-react';
import { WalletMultiButton } from '@solana/wallet-adapter-react-ui';
import { useEffect, useState } from 'react';
import Link from 'next/link';

export default function WalletDebugPage() {
    const wallet = useWallet();
    const [mounted, setMounted] = useState(false);
    const [history, setHistory] = useState<string[]>([]);

    useEffect(() => {
        setMounted(true);
    }, []);

    useEffect(() => {
        if (!mounted) return;

        const logEntry = `[${new Date().toLocaleTimeString()}] Connected: ${wallet.connected}, Connecting: ${wallet.connecting}, Wallet: ${wallet.wallet?.adapter.name || 'none'}`;
        console.log(logEntry);
        setHistory(prev => [...prev.slice(-9), logEntry]);
    }, [wallet.connected, wallet.connecting, wallet.wallet, mounted]);

    if (!mounted) {
        return <div className="min-h-screen bg-black flex items-center justify-center">
            <p className="text-white">Loading...</p>
        </div>;
    }

    return (
        <div className="min-h-screen bg-black text-white p-8">
            <div className="max-w-4xl mx-auto">
                <h1 className="text-3xl font-bold mb-8">Wallet Connection Debug</h1>

                <div className="bg-white/5 border border-white/10 rounded-lg p-6 mb-6">
                    <h2 className="text-xl font-semibold mb-4">Current State</h2>
                    <div className="space-y-2 font-mono text-sm">
                        <div className="flex gap-4">
                            <span className="text-gray-400 w-32">Connected:</span>
                            <span className={wallet.connected ? 'text-green-400' : 'text-red-400'}>
                                {wallet.connected ? '✓ Yes' : '✗ No'}
                            </span>
                        </div>
                        <div className="flex gap-4">
                            <span className="text-gray-400 w-32">Connecting:</span>
                            <span className={wallet.connecting ? 'text-yellow-400' : 'text-gray-500'}>
                                {wallet.connecting ? '⋯ Yes' : '✗ No'}
                            </span>
                        </div>
                        <div className="flex gap-4">
                            <span className="text-gray-400 w-32">Wallet:</span>
                            <span>{wallet.wallet?.adapter.name || 'None'}</span>
                        </div>
                        <div className="flex gap-4">
                            <span className="text-gray-400 w-32">Public Key:</span>
                            <span className="break-all">
                                {wallet.publicKey?.toString() || 'Not connected'}
                            </span>
                        </div>
                        <div className="flex gap-4">
                            <span className="text-gray-400 w-32">Ready State:</span>
                            <span>{wallet.wallet?.readyState || 'N/A'}</span>
                        </div>
                    </div>
                </div>

                <div className="bg-white/5 border border-white/10 rounded-lg p-6 mb-6">
                    <h2 className="text-xl font-semibold mb-4">Connection History</h2>
                    <div className="space-y-1 font-mono text-xs text-gray-400">
                        {history.length === 0 ? (
                            <p>No history yet...</p>
                        ) : (
                            history.map((entry, i) => (
                                <div key={i}>{entry}</div>
                            ))
                        )}
                    </div>
                </div>

                <div className="bg-white/5 border border-white/10 rounded-lg p-6 mb-6">
                    <h2 className="text-xl font-semibold mb-4">Actions</h2>
                    <div className="flex flex-wrap gap-4">
                        <WalletMultiButton />
                        <Link
                            href="/dashboard"
                            className="px-6 py-2 bg-purple-600 hover:bg-purple-700 rounded-lg transition-colors"
                        >
                            Go to Dashboard
                        </Link>
                        <button
                            onClick={() => setHistory([])}
                            className="px-6 py-2 bg-white/10 hover:bg-white/20 rounded-lg transition-colors"
                        >
                            Clear History
                        </button>
                    </div>
                </div>

                <div className="bg-yellow-500/10 border border-yellow-500/20 rounded-lg p-6">
                    <h2 className="text-xl font-semibold mb-2 text-yellow-400">Instructions</h2>
                    <ol className="list-decimal list-inside space-y-2 text-sm text-gray-300">
                        <li>First, connect your wallet using the button above</li>
                        <li>Watch the connection state change in real-time</li>
                        <li>Once connected, try clicking "Go to Dashboard"</li>
                        <li>Check if you stay on the dashboard or get redirected back</li>
                    </ol>
                </div>

                <div className="mt-6">
                    <Link href="/" className="text-purple-400 hover:text-purple-300 transition-colors">
                        ← Back to Home
                    </Link>
                </div>
            </div>
        </div>
    );
}
