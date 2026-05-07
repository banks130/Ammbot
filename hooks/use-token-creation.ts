'use client';

import { useState, useCallback } from 'react';
import { useWallet } from '@solana/wallet-adapter-react';
import { Connection, Transaction } from '@solana/web3.js';

const RPC_URL = process.env.NEXT_PUBLIC_SOLANA_RPC_URL || 'https://api.devnet.solana.com';

export interface UseTokenCreationResult {
  creating: boolean;
  error: string | null;
  success: boolean;
  createToken: (params: {
    name: string;
    symbol: string;
    decimals: number;
    initialSupply: string;
    description?: string;
  }) => Promise<{
    mintAddress: string;
    signature: string;
  }>;
}

export function useTokenCreation(): UseTokenCreationResult {
  const { publicKey, sendTransaction } = useWallet();
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  const createToken = useCallback(
    async (params: {
      name: string;
      symbol: string;
      decimals: number;
      initialSupply: string;
      description?: string;
    }) => {
      if (!publicKey || !sendTransaction) {
        throw new Error('Wallet not connected');
      }

      setCreating(true);
      setError(null);
      setSuccess(false);

      try {
        // Call API to prepare transaction
        const response = await fetch('/api/create-token', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            ...params,
            publicKey: publicKey.toString(),
          }),
        });

        if (!response.ok) {
          const errorData = await response.json();
          throw new Error(errorData.message || 'Failed to prepare token creation');
        }

        const result = await response.json();
        const { transaction, mintAddress } = result.data;

        // Deserialize transaction
        const transactionBuffer = Buffer.from(transaction, 'base64');
        const tx = Transaction.from(transactionBuffer);

        // Set payer
        tx.feePayer = publicKey;

        // Get recent blockhash
        const connection = new Connection(RPC_URL, 'confirmed');
        const { blockhash } = await connection.getLatestBlockhash();
        tx.recentBlockhash = blockhash;

        // Send and confirm transaction
        const signature = await sendTransaction(tx, connection);
        
        // Wait for confirmation
        await connection.confirmTransaction(signature, 'confirmed');

        setSuccess(true);

        return {
          mintAddress,
          signature,
        };
      } catch (err) {
        const errorMsg = err instanceof Error ? err.message : 'Failed to create token';
        setError(errorMsg);
        throw err;
      } finally {
        setCreating(false);
      }
    },
    [publicKey, sendTransaction]
  );

  return {
    creating,
    error,
    success,
    createToken,
  };
}
