/**
 * Wallet Authentication Guard
 * 
 * Protects dashboard routes by requiring wallet connection.
 * Redirects unauthorized users to the landing page.
 * 
 * @module components/auth/WalletGuard
 */

'use client';

import { useEffect, useState } from 'react';
import { useWallet } from '@solana/wallet-adapter-react';
import { useRouter } from 'next/navigation';

interface WalletGuardProps {
    children: React.ReactNode;
}

export default function WalletGuard({ children }: WalletGuardProps) {
    const { connected, connecting, wallet } = useWallet();
    const router = useRouter();
    const [mounted, setMounted] = useState(false);
    const [checkComplete, setCheckComplete] = useState(false);

    useEffect(() => {
        // Mark component as mounted to avoid hydration mismatches
        setMounted(true);
    }, []);

    useEffect(() => {
        // Only check wallet connection after component is fully mounted
        if (!mounted) return;

        // Wait for wallet adapter to finish its initial connection check
        if (connecting) return;

        // Add a delay to ensure wallet adapter state is stable
        const timeoutId = setTimeout(() => {
            setCheckComplete(true);

            // If no wallet is connected and no wallet is selected, redirect
            if (!connected && !wallet) {
                console.log('[WalletGuard] No wallet connected, redirecting to home');
                router.push('/');
            }
        }, 1000); // Give wallet 1 second to auto-connect

        return () => clearTimeout(timeoutId);
    }, [mounted, connecting, connected, wallet, router]);

    // Show loading state while mounting or checking wallet
    if (!mounted || connecting || !checkComplete) {
        return (
            <div className="min-h-screen bg-black flex items-center justify-center">
                <div className="text-center">
                    <div className="inline-block h-8 w-8 animate-spin rounded-full border-4 border-solid border-white border-r-transparent mb-4"></div>
                    <p className="text-white/60 text-sm">
                        {connecting ? 'Connecting wallet...' : 'Loading dashboard...'}
                    </p>
                </div>
            </div>
        );
    }

    // If wallet check is complete but not connected, show connecting state
    // (redirect will happen automatically via useEffect)
    if (!connected) {
        return (
            <div className="min-h-screen bg-black flex items-center justify-center">
                <div className="text-center">
                    <div className="inline-block h-8 w-8 animate-spin rounded-full border-4 border-solid border-white border-r-transparent mb-4"></div>
                    <p className="text-white/60 text-sm">Redirecting...</p>
                </div>
            </div>
        );
    }

    // Render protected content only when wallet is connected
    return <>{children}</>;
}
