'use client';

import { useEffect, useState } from 'react';
import { useWallet } from '@solana/wallet-adapter-react';
import { WalletNotConnectedError } from '@solana/wallet-adapter-base';

interface Token {
  id: string;
  name: string;
  symbol: string;
  decimals: number;
  initial_supply: string;
  mint_address: string;
  created_at: string;
}

export function TokenDashboard() {
  const { publicKey } = useWallet();
  const [tokens, setTokens] = useState<Token[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!publicKey) return;

    const fetchTokens = async () => {
      try {
        setLoading(true);
        // This would connect to Supabase in production
        const response = await fetch(`/api/user-tokens?wallet=${publicKey.toString()}`);
        if (response.ok) {
          const data = await response.json();
          setTokens(data.tokens || []);
        }
      } catch (error) {
        console.error('Failed to fetch tokens:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchTokens();
  }, [publicKey]);

  if (!publicKey) {
    return (
      <div className="card text-center">
        <p className="text-foreground/60">Connect your wallet to view your tokens</p>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="card text-center">
        <p className="text-foreground/60">Loading tokens...</p>
      </div>
    );
  }

  if (tokens.length === 0) {
    return (
      <div className="card text-center">
        <p className="text-foreground/60">No tokens created yet. Create your first token above!</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold">Your Tokens</h2>
      <div className="grid gap-4">
        {tokens.map((token) => (
          <div key={token.id} className="card">
            <div className="flex justify-between items-start">
              <div>
                <h3 className="font-bold text-lg">{token.name}</h3>
                <p className="text-foreground/60 text-sm">{token.symbol}</p>
              </div>
              <div className="text-right">
                <p className="text-sm font-mono text-foreground/60">
                  {token.mint_address.slice(0, 8)}...{token.mint_address.slice(-8)}
                </p>
                <p className="text-xs text-foreground/40">
                  {new Date(token.created_at).toLocaleDateString()}
                </p>
              </div>
            </div>
            <div className="mt-4 grid grid-cols-3 gap-4 text-sm">
              <div>
                <p className="text-foreground/60">Decimals</p>
                <p className="font-mono">{token.decimals}</p>
              </div>
              <div>
                <p className="text-foreground/60">Supply</p>
                <p className="font-mono">{token.initial_supply}</p>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
