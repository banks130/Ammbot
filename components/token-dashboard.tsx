'use client';

import { useEffect, useState } from 'react';
import { useWallet } from '@solana/wallet-adapter-react';
import { Card, Alert, Badge } from './ui';
import { Copy, ExternalLink, Loader } from 'lucide-react';

interface Token {
  id: string;
  name: string;
  symbol: string;
  decimals: number;
  initial_supply: string;
  mint_address: string;
  description?: string;
  created_at: string;
}

export function TokenDashboard() {
  const { publicKey } = useWallet();
  const [tokens, setTokens] = useState<Token[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState<string | null>(null);

  useEffect(() => {
    if (!publicKey) return;

    const fetchTokens = async () => {
      try {
        setLoading(true);
        setError(null);
        const response = await fetch(`/api/user-tokens?wallet=${publicKey.toString()}`);
        if (response.ok) {
          const data = await response.json();
          setTokens(data.tokens || []);
        }
      } catch (err) {
        console.error('Failed to fetch tokens:', err);
        setError('Failed to load tokens');
      } finally {
        setLoading(false);
      }
    };

    fetchTokens();
  }, [publicKey]);

  const copyToClipboard = (text: string, id: string) => {
    navigator.clipboard.writeText(text);
    setCopied(id);
    setTimeout(() => setCopied(null), 2000);
  };

  const getSolscanUrl = (mintAddress: string) => {
    const network = process.env.NEXT_PUBLIC_SOLANA_NETWORK || 'devnet';
    return `https://solscan.io/token/${mintAddress}?cluster=${network}`;
  };

  if (!publicKey) {
    return (
      <Card className="text-center">
        <p className="text-foreground/60">Connect your wallet to view your tokens</p>
      </Card>
    );
  }

  if (loading) {
    return (
      <Card className="text-center py-12">
        <div className="flex justify-center mb-4">
          <Loader className="animate-spin text-primary" size={32} />
        </div>
        <p className="text-foreground/60">Loading your tokens...</p>
      </Card>
    );
  }

  if (error) {
    return <Alert type="error" message={error} />;
  }

  if (tokens.length === 0) {
    return (
      <Card className="text-center py-12">
        <div className="text-4xl mb-4">🪙</div>
        <p className="text-foreground/80 font-semibold mb-2">No tokens yet</p>
        <p className="text-foreground/60">Create your first token using the form on the Create Token tab</p>
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-2xl font-bold">Your Tokens</h2>
        <Badge variant="primary">{tokens.length} tokens</Badge>
      </div>

      <div className="grid gap-4">
        {tokens.map((token) => (
          <Card key={token.id} className="space-y-4">
            <div className="flex justify-between items-start">
              <div className="flex-1">
                <div className="flex items-center gap-3 mb-2">
                  <h3 className="text-xl font-bold">{token.name}</h3>
                  <Badge>{token.symbol}</Badge>
                </div>
                {token.description && (
                  <p className="text-foreground/60 text-sm">{token.description}</p>
                )}
              </div>
              <div className="text-right text-sm text-foreground/60">
                {new Date(token.created_at).toLocaleDateString()}
              </div>
            </div>

            <div className="bg-foreground/5 rounded-lg p-4 border border-foreground/10">
              <div className="flex justify-between items-center gap-2">
                <div className="flex-1 min-w-0">
                  <p className="text-xs text-foreground/60 mb-1">Mint Address</p>
                  <p className="font-mono text-sm break-all">{token.mint_address}</p>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={() => copyToClipboard(token.mint_address, token.id)}
                    className="p-2 hover:bg-foreground/10 rounded-lg transition-colors"
                    title="Copy mint address"
                  >
                    <Copy size={18} className={copied === token.id ? 'text-green-400' : 'text-foreground/60'} />
                  </button>
                  <a
                    href={getSolscanUrl(token.mint_address)}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="p-2 hover:bg-foreground/10 rounded-lg transition-colors"
                    title="View on Solscan"
                  >
                    <ExternalLink size={18} className="text-foreground/60" />
                  </a>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-4 text-sm">
              <div>
                <p className="text-foreground/60">Decimals</p>
                <p className="font-semibold text-lg">{token.decimals}</p>
              </div>
              <div>
                <p className="text-foreground/60">Supply</p>
                <p className="font-mono text-sm">{BigInt(token.initial_supply).toLocaleString()}</p>
              </div>
              <div>
                <p className="text-foreground/60">Created</p>
                <p className="text-xs">{new Date(token.created_at).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}</p>
              </div>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
