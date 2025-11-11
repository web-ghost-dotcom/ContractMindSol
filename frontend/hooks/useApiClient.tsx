/**
 * Hook to configure API client with Solana wallet and connection
 * This hook ensures the API client has access to wallet for x402 payments
 */

'use client';

import { useEffect } from 'react';
import { useWallet, useConnection } from '@solana/wallet-adapter-react';
import { api } from '@/lib/api';

export function useApiClientSetup() {
    const wallet = useWallet();
    const { connection } = useConnection();

    useEffect(() => {
        // Update API client with wallet and connection whenever they change
        if (wallet && wallet.publicKey && wallet.signTransaction) {
            api.setWallet({
                publicKey: wallet.publicKey,
                signTransaction: wallet.signTransaction.bind(wallet),
            });
        }

        if (connection) {
            api.setConnection(connection);
        }
    }, [wallet, wallet.publicKey, wallet.signTransaction, connection]);

    return {
        wallet,
        connection,
        isReady: !!(wallet.publicKey && connection),
    };
}
