'use client';

import { useState } from 'react';
import { useWallet } from '@solana/wallet-adapter-react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Card, Button, Input, Alert } from './ui';
import { Upload } from 'lucide-react';

const airdropSchema = z.object({
  tokenMint: z.string().min(1, 'Token mint required'),
  airdropName: z.string().min(1, 'Campaign name required'),
  amountPerRecipient: z.string().min(1, 'Amount required').regex(/^\d+(\.\d+)?$/, 'Must be a number'),
});

type AirdropFormData = z.infer<typeof airdropSchema>;

export function AirdropTool() {
  const { publicKey } = useWallet();
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [csvData, setCsvData] = useState<string>('');
  const [recipientCount, setRecipientCount] = useState(0);

  const { register, handleSubmit, formState: { errors }, reset } = useForm<AirdropFormData>({
    resolver: zodResolver(airdropSchema),
  });

  const handleCsvUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = (event) => {
      const content = event.target?.result as string;
      const lines = content.split('\n').filter(line => line.trim());
      setRecipientCount(lines.length - 1); // Exclude header
      setCsvData(content);
    };
    reader.readAsText(file);
  };

  const onSubmit = async (data: AirdropFormData) => {
    try {
      setLoading(true);
      setError(null);
      setSuccess(null);

      if (!publicKey) throw new Error('Wallet not connected');
      if (!csvData) throw new Error('Please upload CSV file with recipient addresses');

      const response = await fetch('/api/create-airdrop', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...data,
          csvData,
          recipientCount,
          publicKey: publicKey.toString(),
        }),
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.message);
      }

      setSuccess(`Airdrop campaign "${data.airdropName}" created!`);
      reset();
      setCsvData('');
      setRecipientCount(0);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create airdrop');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card className="space-y-6 max-w-2xl mx-auto">
      <div>
        <h2 className="text-2xl font-bold mb-2">Token Airdrop Campaign</h2>
        <p className="text-foreground/60">Distribute tokens to multiple recipients at once</p>
      </div>

      {error && <Alert type="error" message={error} />}
      {success && <Alert type="success" message={success} />}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        <Input label="Token Mint Address" placeholder="TokenkegQfeZyiNwAJsyFbPVwwQQftas5LWBqqto2WLw" {...register('tokenMint')} error={errors.tokenMint?.message} />

        <Input label="Campaign Name" placeholder="Pre-launch Airdrop 2024" {...register('airdropName')} error={errors.airdropName?.message} />

        <Input label="Amount per Recipient" type="number" placeholder="100" {...register('amountPerRecipient')} error={errors.amountPerRecipient?.message} />

        <div>
          <label className="block text-sm font-medium mb-2">Upload Recipients CSV</label>
          <div className="border-2 border-dashed border-foreground/20 rounded-lg p-8 text-center cursor-pointer hover:border-primary/50 transition-colors">
            <input
              type="file"
              accept=".csv"
              onChange={handleCsvUpload}
              className="hidden"
              id="csv-upload"
            />
            <label htmlFor="csv-upload" className="cursor-pointer flex flex-col items-center gap-2">
              <Upload size={24} className="text-foreground/60" />
              <p className="text-sm text-foreground/60">Click to upload CSV or drag and drop</p>
              <p className="text-xs text-foreground/40">Format: wallet_address, amount (per row)</p>
            </label>
          </div>
          {csvData && <p className="text-green-400 text-sm mt-2">{recipientCount} recipients loaded</p>}
        </div>

        <Button type="submit" disabled={loading || !publicKey || !csvData} className="w-full">
          {loading ? 'Processing Airdrop...' : 'Create Airdrop Campaign'}
        </Button>
      </form>
    </Card>
  );
}
