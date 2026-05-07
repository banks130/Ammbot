'use client';

import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useState } from 'react';
import { useWallet } from '@solana/wallet-adapter-react';
import { WalletNotConnectedError } from '@solana/wallet-adapter-base';
import { Card, Button, Input, Alert } from './ui';

const tokenSchema = z.object({
  name: z.string().min(1, 'Token name is required').max(32, 'Name must be 32 characters or less'),
  symbol: z.string().min(1, 'Symbol is required').max(10, 'Symbol must be 10 characters or less').toUpperCase(),
  decimals: z.coerce.number().min(0, 'Decimals must be 0 or more').max(18, 'Decimals must be 18 or less'),
  initialSupply: z.string().min(1, 'Supply is required').regex(/^\d+$/, 'Supply must be a number'),
  description: z.string().optional().default(''),
});

type TokenFormData = z.infer<typeof tokenSchema>;

export function TokenCreationForm() {
  const { publicKey, signTransaction } = useWallet();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [createdToken, setCreatedToken] = useState<{
    symbol: string;
    mintAddress: string;
    signature: string;
  } | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors },
    reset,
  } = useForm<TokenFormData>({
    resolver: zodResolver(tokenSchema),
    defaultValues: {
      decimals: 6,
      description: '',
    },
  });

  const onSubmit = async (data: TokenFormData) => {
    try {
      setError(null);
      setSuccess(null);
      setCreatedToken(null);

      if (!publicKey) {
        throw new WalletNotConnectedError();
      }

      setLoading(true);

      // Validate supply is a reasonable number
      const supplyNum = BigInt(data.initialSupply);
      if (supplyNum === BigInt(0)) {
        throw new Error('Supply must be greater than 0');
      }

      // Call API to create token
      const response = await fetch('/api/create-token', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...data,
          publicKey: publicKey.toString(),
        }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to create token');
      }

      const result = await response.json();
      setCreatedToken({
        symbol: data.symbol,
        mintAddress: result.data.mintAddress,
        signature: result.signature,
      });
      setSuccess(`Token "${data.name}" created successfully!`);
      reset();
    } catch (err) {
      console.error('Token creation error:', err);
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card className="space-y-6 max-w-2xl mx-auto">
      <div>
        <h2 className="text-2xl font-bold mb-2">Create New Token</h2>
        <p className="text-foreground/60">Set up your Solana token with custom parameters</p>
      </div>

      {error && <Alert type="error" message={error} />}

      {success && (
        <div>
          <Alert type="success" message={success} />
          {createdToken && (
            <div className="mt-4 p-4 bg-foreground/5 rounded-lg border border-foreground/10">
              <h3 className="font-semibold mb-3">Token Created!</h3>
              <div className="space-y-2 text-sm">
                <div>
                  <p className="text-foreground/60">Token Symbol</p>
                  <p className="font-mono text-primary">{createdToken.symbol}</p>
                </div>
                <div>
                  <p className="text-foreground/60">Mint Address</p>
                  <p className="font-mono text-sm break-all">{createdToken.mintAddress}</p>
                </div>
                <button
                  onClick={() => {
                    navigator.clipboard.writeText(createdToken.mintAddress);
                  }}
                  className="text-accent hover:underline text-sm mt-2"
                >
                  Copy Mint Address
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Input
            label="Token Name"
            placeholder="e.g., My Amazing Token"
            {...register('name')}
            error={errors.name?.message}
          />

          <Input
            label="Symbol"
            placeholder="e.g., MAT"
            {...register('symbol')}
            error={errors.symbol?.message}
          />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Input
            label="Decimals"
            type="number"
            placeholder="6"
            {...register('decimals')}
            error={errors.decimals?.message}
          />

          <Input
            label="Initial Supply"
            placeholder="1000000"
            {...register('initialSupply')}
            error={errors.initialSupply?.message}
          />
        </div>

        <div>
          <label className="block text-sm font-medium mb-2">Description (Optional)</label>
          <textarea
            placeholder="Describe your token, its purpose, and features..."
            className="w-full px-4 py-2 bg-foreground/10 border border-foreground/20 rounded-lg text-foreground placeholder:text-foreground/50 focus:outline-none focus:border-primary"
            rows={4}
            {...register('description')}
          />
        </div>

        <div className="flex gap-4">
          <Button
            type="submit"
            disabled={loading || !publicKey}
            className="flex-1"
          >
            {loading ? 'Creating Token...' : 'Create Token'}
          </Button>
          <Button
            type="button"
            variant="secondary"
            onClick={() => reset()}
            disabled={loading}
            className="flex-1"
          >
            Reset
          </Button>
        </div>

        {!publicKey && (
          <Alert type="info" message="Please connect your wallet to create a token" />
        )}
      </form>
    </Card>
  );
}
