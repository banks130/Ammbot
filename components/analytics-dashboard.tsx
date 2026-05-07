'use client';

import { useEffect, useState } from 'react';
import { useWallet } from '@solana/wallet-adapter-react';
import { Card, Alert, Badge } from './ui';
import { TrendingUp, Users, DollarSign, BarChart3 } from 'lucide-react';

interface TokenStats {
  tokenId: string;
  name: string;
  symbol: string;
  holderCount: number;
  transactionCount: number;
  volume24h: string;
  marketCap: string;
  price: number | null;
  createdAt: string;
}

export function AnalyticsDashboard() {
  const { publicKey } = useWallet();
  const [tokens, setTokens] = useState<TokenStats[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!publicKey) return;

    const fetchAnalytics = async () => {
      try {
        setLoading(true);
        setError(null);
        const response = await fetch(`/api/token-analytics?wallet=${publicKey.toString()}`);
        if (response.ok) {
          const data = await response.json();
          setTokens(data.tokens || []);
        }
      } catch (err) {
        console.error('Failed to fetch analytics:', err);
        setError('Failed to load analytics');
      } finally {
        setLoading(false);
      }
    };

    fetchAnalytics();
  }, [publicKey]);

  if (!publicKey) {
    return (
      <Card className="text-center">
        <p className="text-foreground/60">Connect your wallet to view analytics</p>
      </Card>
    );
  }

  if (error) {
    return <Alert type="error" message={error} />;
  }

  if (loading) {
    return (
      <Card className="text-center py-12">
        <p className="text-foreground/60">Loading analytics...</p>
      </Card>
    );
  }

  if (tokens.length === 0) {
    return (
      <Card className="text-center py-12">
        <BarChart3 className="mx-auto mb-4 text-foreground/40" size={32} />
        <p className="text-foreground/60">No analytics data available yet</p>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">Token Analytics</h2>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {tokens.map((token) => (
          <Card key={token.tokenId} className="space-y-4">
            <div className="flex justify-between items-start">
              <div>
                <h3 className="font-bold text-lg">{token.name}</h3>
                <p className="text-foreground/60 text-sm">{token.symbol}</p>
              </div>
              {token.price && <Badge variant="primary">${token.price.toFixed(6)}</Badge>}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="bg-foreground/5 rounded p-3">
                <div className="flex items-center gap-2 mb-1">
                  <Users size={16} className="text-blue-400" />
                  <p className="text-xs text-foreground/60">Holders</p>
                </div>
                <p className="font-semibold">{token.holderCount.toLocaleString()}</p>
              </div>

              <div className="bg-foreground/5 rounded p-3">
                <div className="flex items-center gap-2 mb-1">
                  <TrendingUp size={16} className="text-green-400" />
                  <p className="text-xs text-foreground/60">Transactions</p>
                </div>
                <p className="font-semibold">{token.transactionCount.toLocaleString()}</p>
              </div>

              <div className="bg-foreground/5 rounded p-3">
                <div className="flex items-center gap-2 mb-1">
                  <DollarSign size={16} className="text-yellow-400" />
                  <p className="text-xs text-foreground/60">Volume 24h</p>
                </div>
                <p className="font-mono text-sm">${parseFloat(token.volume24h).toFixed(2)}</p>
              </div>

              <div className="bg-foreground/5 rounded p-3">
                <div className="flex items-center gap-2 mb-1">
                  <BarChart3 size={16} className="text-purple-400" />
                  <p className="text-xs text-foreground/60">Market Cap</p>
                </div>
                <p className="font-mono text-sm">${parseFloat(token.marketCap).toFixed(2)}</p>
              </div>
            </div>

            <div className="pt-3 border-t border-foreground/10 text-xs text-foreground/60">
              Created {new Date(token.createdAt).toLocaleDateString()}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
