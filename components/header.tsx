'use client';

import React from 'react';
import { useWallet } from '@solana/wallet-adapter-react';
import { WalletMultiButton } from '@solana/wallet-adapter-react-ui';
import Link from 'next/link';

export function Header() {
  const { publicKey, wallet } = useWallet();

  return (
    <header className="border-b border-foreground/10 bg-background/50 backdrop-blur-sm sticky top-0 z-40">
      <div className="max-w-7xl mx-auto px-4 py-4 flex justify-between items-center">
        <Link href="/" className="flex flex-col">
          <h1 className="text-2xl font-bold text-primary">⚡ Token Launcher</h1>
          <p className="text-foreground/60 text-xs">Create Solana tokens without code</p>
        </Link>
        
        <div className="flex items-center gap-4">
          {publicKey && wallet && (
            <div className="flex items-center gap-2">
              <div className="text-right text-sm">
                <p className="text-foreground/80 font-medium">
                  {wallet.adapter.name}
                </p>
                <p className="text-foreground/60 font-mono text-xs">
                  {publicKey.toString().slice(0, 4)}...{publicKey.toString().slice(-4)}
                </p>
              </div>
            </div>
          )}
          <WalletMultiButton style={{ backgroundColor: 'hsl(var(--primary))' }} />
        </div>
      </div>
    </header>
  );
}
