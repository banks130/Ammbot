'use client';

import { Header } from '@/components/header';
import { TokenCreationForm } from '@/components/token-creation-form';
import { TokenDashboard } from '@/components/token-dashboard';
import { LiquidityPoolCreator } from '@/components/liquidity-pool-creator';
import { AirdropTool } from '@/components/airdrop-tool';
import { TokenManagement } from '@/components/token-management';
import { NFTLauncher } from '@/components/nft-launcher';
import { AnalyticsDashboard } from '@/components/analytics-dashboard';
import { StakingProgram } from '@/components/staking-program';
import { useState } from 'react';

type Tab = 'create' | 'dashboard' | 'lp' | 'airdrop' | 'manage' | 'nft' | 'analytics' | 'staking';

const tabs: { id: Tab; label: string; icon: string }[] = [
  { id: 'create', label: 'Create Token', icon: '🪙' },
  { id: 'dashboard', label: 'My Tokens', icon: '📊' },
  { id: 'lp', label: 'Liquidity Pool', icon: '💧' },
  { id: 'airdrop', label: 'Airdrop', icon: '🎁' },
  { id: 'manage', label: 'Manage', icon: '⚙️' },
  { id: 'nft', label: 'NFT Launch', icon: '🖼️' },
  { id: 'analytics', label: 'Analytics', icon: '📈' },
  { id: 'staking', label: 'Staking', icon: '🔒' },
];

export default function Home() {
  const [activeTab, setActiveTab] = useState<Tab>('create');

  return (
    <main className="min-h-screen bg-background">
      <Header />
      <div className="max-w-7xl mx-auto px-4 py-12">
        {/* Tab Navigation */}
        <div className="mb-8 overflow-x-auto border-b border-foreground/10">
          <div className="flex gap-2 whitespace-nowrap">
            {tabs.map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`px-4 py-2 font-semibold transition-colors flex items-center gap-2 ${
                  activeTab === tab.id
                    ? 'text-primary border-b-2 border-primary'
                    : 'text-foreground/60 hover:text-foreground'
                }`}
              >
                <span>{tab.icon}</span>
                <span className="hidden sm:inline">{tab.label}</span>
              </button>
            ))}
          </div>
        </div>

        {/* Content */}
        {activeTab === 'create' && (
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
        )}

        {activeTab === 'dashboard' && <TokenDashboard />}
        {activeTab === 'lp' && <LiquidityPoolCreator />}
        {activeTab === 'airdrop' && <AirdropTool />}
        {activeTab === 'manage' && <TokenManagement />}
        {activeTab === 'nft' && <NFTLauncher />}
        {activeTab === 'analytics' && <AnalyticsDashboard />}
        {activeTab === 'staking' && <StakingProgram />}
      </div>
    </main>
  );
}
