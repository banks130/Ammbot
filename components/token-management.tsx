'use client';

import { useState } from 'react';
import { useWallet } from '@solana/wallet-adapter-react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Card, Button, Input, Alert, Badge } from './ui';
import { Flame, Lock, XCircle } from 'lucide-react';

const actionSchema = z.object({
  tokenMint: z.string().min(1, 'Token mint required'),
  actionType: z.enum(['burn', 'freeze', 'revoke'], { errorMap: () => ({ message: 'Select an action' }) }),
  amount: z.string().optional(),
  description: z.string().optional(),
});

type ActionFormData = z.infer<typeof actionSchema>;

const ActionIcon = ({ type }: { type: string }) => {
  switch (type) {
    case 'burn':
      return <Flame size={20} className="text-red-400" />;
    case 'freeze':
      return <Lock size={20} className="text-blue-400" />;
    case 'revoke':
      return <XCircle size={20} className="text-yellow-400" />;
    default:
      return null;
  }
};

export function TokenManagement() {
  const { publicKey } = useWallet();
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedAction, setSelectedAction] = useState<string>('burn');

  const { register, handleSubmit, formState: { errors }, reset } = useForm<ActionFormData>({
    resolver: zodResolver(actionSchema),
    defaultValues: { actionType: 'burn' },
  });

  const onSubmit = async (data: ActionFormData) => {
    try {
      setLoading(true);
      setError(null);
      setSuccess(null);

      if (!publicKey) throw new Error('Wallet not connected');

      const response = await fetch('/api/token-actions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...data,
          publicKey: publicKey.toString(),
        }),
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.message);
      }

      const actionNames = { burn: 'Burned', freeze: 'Frozen', revoke: 'Revoked' };
      setSuccess(`Token ${actionNames[data.actionType as keyof typeof actionNames]} successfully!`);
      reset();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to perform action');
    } finally {
      setLoading(false);
    }
  };

  const actionDescriptions = {
    burn: 'Permanently remove tokens from circulation',
    freeze: 'Prevent token transfers (freezes all accounts)',
    revoke: 'Remove mint/freeze authority permanently',
  };

  return (
    <Card className="space-y-6 max-w-2xl mx-auto">
      <div>
        <h2 className="text-2xl font-bold mb-2">Token Management</h2>
        <p className="text-foreground/60">Execute advanced token operations</p>
      </div>

      {error && <Alert type="error" message={error} />}
      {success && <Alert type="success" message={success} />}

      {/* Action Selection Cards */}
      <div className="grid grid-cols-3 gap-3 mb-6">
        {(['burn', 'freeze', 'revoke'] as const).map((action) => (
          <button
            key={action}
            onClick={() => setSelectedAction(action)}
            className={`p-4 rounded-lg border-2 transition-all flex flex-col items-center gap-2 ${
              selectedAction === action
                ? 'border-primary bg-primary/10'
                : 'border-foreground/10 hover:border-foreground/20'
            }`}
          >
            <ActionIcon type={action} />
            <span className="text-sm font-semibold capitalize">{action}</span>
            <p className="text-xs text-foreground/60">{actionDescriptions[action].split(' ')[0]}</p>
          </button>
        ))}
      </div>

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        <Input label="Token Mint Address" placeholder="TokenkegQfeZyiNwAJsyFbPVwwQQftas5LWBqqto2WLw" {...register('tokenMint')} error={errors.tokenMint?.message} />

        <input type="hidden" {...register('actionType')} value={selectedAction} />

        {selectedAction === 'burn' && (
          <Input label="Amount to Burn" type="number" placeholder="1000000" {...register('amount')} error={errors.amount?.message} />
        )}

        <div>
          <label className="block text-sm font-medium mb-2">Description (Optional)</label>
          <textarea
            placeholder="Why are you performing this action?"
            className="w-full px-4 py-2 bg-foreground/10 border border-foreground/20 rounded-lg text-foreground placeholder:text-foreground/50"
            rows={3}
            {...register('description')}
          />
        </div>

        <div className="bg-yellow-400/10 border border-yellow-400/20 rounded-lg p-4">
          <p className="text-sm text-yellow-400">
            {selectedAction === 'revoke' && '⚠ This action is permanent and cannot be undone!'}
            {selectedAction === 'freeze' && '⚠ This will freeze all token accounts!'}
            {selectedAction === 'burn' && '⚠ Burned tokens cannot be recovered!'}
          </p>
        </div>

        <Button type="submit" disabled={loading || !publicKey} className="w-full">
          {loading ? 'Processing...' : `Confirm ${selectedAction.charAt(0).toUpperCase() + selectedAction.slice(1)}`}
        </Button>
      </form>
    </Card>
  );
}
