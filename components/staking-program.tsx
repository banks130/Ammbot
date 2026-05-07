'use client';

import { useState } from 'react';
import { useWallet } from '@solana/wallet-adapter-react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Card, Button, Input, Alert, Badge } from './ui';
import { Lock, Zap } from 'lucide-react';

const stakingSchema = z.object({
  tokenMint: z.string().min(1, 'Token mint required'),
  rewardRate: z.string().min(1, 'Reward rate required').regex(/^\d+(\.\d+)?$/, 'Must be a number'),
  lockPeriodDays: z.string().min(1, 'Lock period required').regex(/^\d+$/, 'Must be a number'),
});

type StakingFormData = z.infer<typeof stakingSchema>;

export function StakingProgram() {
  const { publicKey } = useWallet();
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [programs, setPrograms] = useState([]);

  const { register, handleSubmit, formState: { errors }, reset } = useForm<StakingFormData>({
    resolver: zodResolver(stakingSchema),
  });

  const onSubmit = async (data: StakingFormData) => {
    try {
      setLoading(true);
      setError(null);
      setSuccess(null);

      if (!publicKey) throw new Error('Wallet not connected');

      const lockPeriodSeconds = parseInt(data.lockPeriodDays) * 24 * 60 * 60;

      const response = await fetch('/api/create-staking-program', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          tokenMint: data.tokenMint,
          rewardRate: parseFloat(data.rewardRate),
          lockPeriod: lockPeriodSeconds,
          publicKey: publicKey.toString(),
        }),
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.message);
      }

      setSuccess('Staking program created successfully!');
      reset();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create staking program');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      <div>
        <h2 className="text-2xl font-bold mb-2">Staking Program</h2>
        <p className="text-foreground/60">Create a staking vault and reward system for your token</p>
      </div>

      <div className="grid md:grid-cols-2 gap-6">
        <Card className="space-y-6">
          <div>
            <h3 className="font-bold mb-2">Create Staking Program</h3>
            <p className="text-foreground/60 text-sm">Set up staking rewards</p>
          </div>

          {error && <Alert type="error" message={error} />}
          {success && <Alert type="success" message={success} />}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <Input label="Token Mint Address" placeholder="TokenkegQfeZyiNwAJsyFbPVwwQQftas5LWBqqto2WLw" {...register('tokenMint')} error={errors.tokenMint?.message} />

            <Input label="Annual Reward Rate (%)" type="number" placeholder="50" step="0.1" {...register('rewardRate')} error={errors.rewardRate?.message} />

            <Input label="Lock Period (Days)" type="number" placeholder="365" {...register('lockPeriodDays')} error={errors.lockPeriodDays?.message} />

            <Button type="submit" disabled={loading || !publicKey} className="w-full">
              {loading ? 'Creating Program...' : 'Create Staking Program'}
            </Button>
          </form>
        </Card>

        <Card className="space-y-4">
          <h3 className="font-bold mb-2">How It Works</h3>
          <div className="space-y-3">
            <div className="flex gap-3">
              <Zap size={20} className="text-yellow-400 flex-shrink-0 mt-1" />
              <div>
                <p className="font-medium text-sm">Staking Vault</p>
                <p className="text-foreground/60 text-xs">Token holders can deposit and lock tokens</p>
              </div>
            </div>
            <div className="flex gap-3">
              <Lock size={20} className="text-blue-400 flex-shrink-0 mt-1" />
              <div>
                <p className="font-medium text-sm">Lock Period</p>
                <p className="text-foreground/60 text-xs">Tokens are locked for the specified duration</p>
              </div>
            </div>
            <div className="flex gap-3">
              <Badge variant="primary">APY</Badge>
              <div>
                <p className="font-medium text-sm">Earn Rewards</p>
                <p className="text-foreground/60 text-xs">Users earn rewards at the set annual percentage</p>
              </div>
            </div>
          </div>
        </Card>
      </div>

      <Card className="space-y-4">
        <h3 className="font-bold">Active Staking Programs</h3>
        {programs.length === 0 ? (
          <p className="text-foreground/60 text-sm">No active staking programs yet</p>
        ) : (
          <div className="space-y-2">
            {/* Staking programs will be displayed here */}
          </div>
        )}
      </Card>
    </div>
  );
}
