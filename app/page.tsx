'use client';

import { Header } from '@/components/header';
import { TokenCreationForm } from '@/components/token-creation-form';
import { TokenDashboard } from '@/components/token-dashboard';
import { useState } from 'react';

export default function Home() {
  const [activeTab, setActiveTab] = useState<'create' | 'dashboard'>('create');

  return (
    <main className="min-h-screen bg-background">
      <Header />
      <div className="max-w-7xl mx-auto px-4 py-12">
        <div className="mb-8 border-b border-foreground/10">
          <div className="flex gap-4">
            <button
              onClick={() => setActiveTab('create')}
              className={`px-4 py-2 font-semibold transition-colors ${
                activeTab === 'create'
                  ? 'text-primary border-b-2 border-primary'
                  : 'text-foreground/60 hover:text-foreground'
              }`}
            >
              Create Token
            </button>
            <button
              onClick={() => setActiveTab('dashboard')}
              className={`px-4 py-2 font-semibold transition-colors ${
                activeTab === 'dashboard'
                  ? 'text-primary border-b-2 border-primary'
                  : 'text-foreground/60 hover:text-foreground'
              }`}
            >
              My Tokens
            </button>
          </div>
        </div>

        {activeTab === 'create' ? (
          <>
            <div className="grid md:grid-cols-3 gap-8 mb-12">
              <div className="card text-center">
                <div className="text-3xl mb-2">🪙</div>
                <h3 className="font-bold mb-2">Create Tokens</h3>
                <p className="text-foreground/60 text-sm">Deploy SPL tokens on Solana without writing code</p>
              </div>
              <div className="card text-center">
                <div className="text-3xl mb-2">🎨</div>
                <h3 className="font-bold mb-2">Customize</h3>
                <p className="text-foreground/60 text-sm">Set metadata, supply, and decimals for your token</p>
              </div>
              <div className="card text-center">
                <div className="text-3xl mb-2">⚡</div>
                <h3 className="font-bold mb-2">Instant Deploy</h3>
                <p className="text-foreground/60 text-sm">Launch directly from your wallet in seconds</p>
              </div>
            </div>

            <TokenCreationForm />
          </>
        ) : (
          <TokenDashboard />
        )}
      </div>
    </main>
  );
}
