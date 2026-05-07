'use client';

import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useState } from 'react';
import { useWallet } from '@solana/wallet-adapter-react';
import { WalletNotConnectedError } from '@solana/wallet-adapter-base';

const tokenSchema = z.object({
  name: z.string().min(1, 'Token name is required').max(32, 'Name too long'),
  symbol: z.string().min(1, 'Symbol is required').max(10, 'Symbol too long'),
  decimals: z.coerce.number().min(0).max(18, 'Decimals between 0-18'),
  initialSupply: z.string().min(1, 'Supply is required'),
  description: z.string().optional(),
});

type TokenFormData = z.infer<typeof tokenSchema>;

export function TokenCreationForm() {
  const { publicKey, signTransaction } = useWallet();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors },
    reset,
  } = useForm<TokenFormData>({
    resolver: zodResolver(tokenSchema),
  });

  const onSubmit = async (data: TokenFormData) => {
    try {
      setError(null);
      setSuccess(null);

      if (!publicKey) {
        throw new WalletNotConnectedError();
      }

      setLoading(true);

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
      setSuccess(`Token created! Signature: ${result.signature}`);
      reset();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="card space-y-6 max-w-2xl mx-auto">
      <div>
        <h2 className="text-xl font-bold mb-6">Create New Token</h2>
      </div>

      {error && (
        <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-4 text-red-400">
          {error}
        </div>
      )}

      {success && (
        <div className="bg-green-500/10 border border-green-500/20 rounded-lg p-4 text-green-400">
          {success}
        </div>
      )}

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium mb-2">Token Name</label>
          <input
            type="text"
            placeholder="e.g., My Token"
            className="input-field w-full"
            {...register('name')}
          />
          {errors.name && <p className="text-red-400 text-sm mt-1">{errors.name.message}</p>}
        </div>

        <div>
          <label className="block text-sm font-medium mb-2">Symbol</label>
          <input
            type="text"
            placeholder="e.g., MYT"
            className="input-field w-full"
            {...register('symbol')}
          />
          {errors.symbol && <p className="text-red-400 text-sm mt-1">{errors.symbol.message}</p>}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium mb-2">Decimals</label>
          <input
            type="number"
            placeholder="6"
            className="input-field w-full"
            defaultValue="6"
            {...register('decimals')}
          />
          {errors.decimals && <p className="text-red-400 text-sm mt-1">{errors.decimals.message}</p>}
        </div>

        <div>
          <label className="block text-sm font-medium mb-2">Initial Supply</label>
          <input
            type="text"
            placeholder="1000000"
            className="input-field w-full"
            {...register('initialSupply')}
          />
          {errors.initialSupply && <p className="text-red-400 text-sm mt-1">{errors.initialSupply.message}</p>}
        </div>
      </div>

      <div>
        <label className="block text-sm font-medium mb-2">Description (Optional)</label>
        <textarea
          placeholder="Describe your token..."
          className="input-field w-full"
          rows={3}
          {...register('description')}
        />
      </div>

      <button
        type="submit"
        disabled={loading || !publicKey}
        className="btn-primary w-full disabled:opacity-50 disabled:cursor-not-allowed"
      >
        {loading ? 'Creating Token...' : 'Create Token'}
      </button>
    </form>
  );
}
