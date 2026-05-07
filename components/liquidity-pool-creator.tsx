'use client';

import { useState } from 'react';
import { useWallet } from '@solana/wallet-adapter-react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Card, Button, Input, Alert, Badge } from './ui';

const lpSchema = z.object({
  tokenMint: z.string().min(1, 'Token mint required'),
  quoteToken: z.enum(['SOL', 'USDC', 'USDT'], { errorMap: () => ({ message: 'Select a quote token' }) }),
  liquidityAmount: z.string().min(1, 'Liquidity amount required').regex(/^\d+(\.\d+)?$/, 'Must be a number'),
  dexProgram: z.enum(['raydium', 'orca'], { errorMap: () => ({ message: 'Select a DEX' }) }),
});

type LPFormData = z.infer<typeof lpSchema>;

export function LiquidityPoolCreator() {
  const { publicKey } = useWallet();
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const { register, handleSubmit, formState: { errors }, reset } = useForm<LPFormData>({
    resolver: zodResolver(lpSchema),
    defaultValues: { quoteToken: 'SOL', dexProgram: 'raydium' },
  });

  const onSubmit = async (data: LPFormData) => {
    try {
      setLoading(true);
      setError(null);
      setSuccess(null);

      if (!publicKey) throw new Error('Wallet not connected');

      const response = await fetch('/api/create-liquidity-pool', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...data, publicKey: publicKey.toString() }),
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.message);
      }

      setSuccess('Liquidity pool created successfully!');
      reset();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create pool');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card className="space-y-6 max-w-2xl mx-auto">
      <div>
        <h2 className="text-2xl font-bold mb-2">Create Liquidity Pool</h2>
        <p className="text-foreground/60">Create a DEX pool for your token on Raydium or Orca</p>
      </div>

      {error && <Alert type="error" message={error} />}
      {success && <Alert type="success" message={success} />}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        <Input label="Token Mint Address" placeholder="TokenkegQfeZyiNwAJsyFbPVwwQQftas5LWBqqto2WLw" {...register('tokenMint')} error={errors.tokenMint?.message} />

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium mb-2">Quote Token</label>
            <select {...register('quoteToken')} className="w-full px-4 py-2 bg-foreground/10 border border-foreground/20 rounded-lg text-foreground">
              <option value="SOL">SOL</option>
              <option value="USDC">USDC</option>
              <option value="USDT">USDT</option>
            </select>
          </div>
          <Input label="Liquidity Amount" type="number" placeholder="10" {...register('liquidityAmount')} error={errors.liquidityAmount?.message} />
        </div>

        <div>
          <label className="block text-sm font-medium mb-2">DEX Program</label>
          <select {...register('dexProgram')} className="w-full px-4 py-2 bg-foreground/10 border border-foreground/20 rounded-lg text-foreground">
            <option value="raydium">Raydium</option>
            <option value="orca">Orca</option>
          </select>
          {errors.dexProgram && <p className="text-red-400 text-sm mt-1">{errors.dexProgram.message}</p>}
        </div>

        <Button type="submit" disabled={loading || !publicKey} className="w-full">
          {loading ? 'Creating Pool...' : 'Create Liquidity Pool'}
        </Button>
      </form>
    </Card>
  );
}
