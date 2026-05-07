'use client';

import React from 'react';
import { useWallet } from '@solana/wallet-adapter-react';
import { WalletMultiButton } from '@solana/wallet-adapter-react-ui';

export function Header() {
  const { publicKey } = useWallet();

  return (
    <header className="border-b border-foreground/10 bg-background">
      <div className="max-w-7xl mx-auto px-4 py-4 flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-primary">Token Launcher</h1>
          <p className="text-foreground/60 text-sm">Create Solana tokens & NFTs with no code</p>
        </div>
        <div className="flex items-center gap-4">
          {publicKey && (
            <div className="text-sm text-foreground/80">
              {publicKey.toString().slice(0, 4)}...{publicKey.toString().slice(-4)}
            </div>
          )}
          <WalletMultiButton style={{ backgroundColor: 'hsl(var(--primary))' }} />
        </div>
      </div>
    </header>
  );
}
