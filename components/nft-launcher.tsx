'use client';

import { useState } from 'react';
import { useWallet } from '@solana/wallet-adapter-react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Card, Button, Input, Alert } from './ui';
import { Upload } from 'lucide-react';

const nftSchema = z.object({
  collectionName: z.string().min(1, 'Collection name required'),
  collectionSymbol: z.string().min(1, 'Symbol required').max(10),
  description: z.string().optional(),
  totalSupply: z.string().min(1, 'Total supply required').regex(/^\d+$/, 'Must be a number'),
  royaltyPercentage: z.string().regex(/^\d+(\.\d+)?$/, 'Must be a number').optional(),
});

type NFTFormData = z.infer<typeof nftSchema>;

export function NFTLauncher() {
  const { publicKey } = useWallet();
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [collectionImage, setCollectionImage] = useState<File | null>(null);
  const [nftMetadata, setNftMetadata] = useState<string>('');

  const { register, handleSubmit, formState: { errors }, reset } = useForm<NFTFormData>({
    resolver: zodResolver(nftSchema),
    defaultValues: { royaltyPercentage: '5' },
  });

  const handleImageUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file && file.type.startsWith('image/')) {
      setCollectionImage(file);
    } else {
      setError('Please upload a valid image file');
    }
  };

  const handleMetadataUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = (event) => {
      const content = event.target?.result as string;
      setNftMetadata(content);
    };
    reader.readAsText(file);
  };

  const onSubmit = async (data: NFTFormData) => {
    try {
      setLoading(true);
      setError(null);
      setSuccess(null);

      if (!publicKey) throw new Error('Wallet not connected');
      if (!collectionImage) throw new Error('Please upload collection image');

      const formData = new FormData();
      formData.append('collectionName', data.collectionName);
      formData.append('collectionSymbol', data.collectionSymbol);
      formData.append('description', data.description || '');
      formData.append('totalSupply', data.totalSupply);
      formData.append('royaltyPercentage', data.royaltyPercentage || '5');
      formData.append('image', collectionImage);
      if (nftMetadata) formData.append('metadata', nftMetadata);
      formData.append('publicKey', publicKey.toString());

      const response = await fetch('/api/create-nft-collection', {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.message);
      }

      setSuccess('NFT collection created successfully!');
      reset();
      setCollectionImage(null);
      setNftMetadata('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create NFT collection');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card className="space-y-6 max-w-2xl mx-auto">
      <div>
        <h2 className="text-2xl font-bold mb-2">Create NFT Collection</h2>
        <p className="text-foreground/60">Launch a new NFT collection on Solana</p>
      </div>

      {error && <Alert type="error" message={error} />}
      {success && <Alert type="success" message={success} />}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        <div className="grid grid-cols-2 gap-4">
          <Input label="Collection Name" placeholder="Cosmic Apes" {...register('collectionName')} error={errors.collectionName?.message} />
          <Input label="Symbol" placeholder="CA" {...register('collectionSymbol')} error={errors.collectionSymbol?.message} />
        </div>

        <div>
          <label className="block text-sm font-medium mb-2">Description</label>
          <textarea
            placeholder="Describe your NFT collection..."
            className="w-full px-4 py-2 bg-foreground/10 border border-foreground/20 rounded-lg text-foreground placeholder:text-foreground/50"
            rows={3}
            {...register('description')}
          />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <Input label="Total Supply" type="number" placeholder="1000" {...register('totalSupply')} error={errors.totalSupply?.message} />
          <Input label="Royalty %" type="number" placeholder="5" {...register('royaltyPercentage')} error={errors.royaltyPercentage?.message} />
        </div>

        <div>
          <label className="block text-sm font-medium mb-2">Collection Image</label>
          <div className="border-2 border-dashed border-foreground/20 rounded-lg p-8 text-center cursor-pointer hover:border-primary/50 transition-colors">
            <input
              type="file"
              accept="image/*"
              onChange={handleImageUpload}
              className="hidden"
              id="image-upload"
            />
            <label htmlFor="image-upload" className="cursor-pointer flex flex-col items-center gap-2">
              <Upload size={24} className="text-foreground/60" />
              <p className="text-sm text-foreground/60">Click to upload image</p>
              {collectionImage && <p className="text-green-400 text-sm">{collectionImage.name}</p>}
            </label>
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium mb-2">NFT Metadata (JSON - Optional)</label>
          <div className="border-2 border-dashed border-foreground/20 rounded-lg p-6 text-center cursor-pointer hover:border-primary/50 transition-colors">
            <input
              type="file"
              accept=".json"
              onChange={handleMetadataUpload}
              className="hidden"
              id="metadata-upload"
            />
            <label htmlFor="metadata-upload" className="cursor-pointer">
              <p className="text-sm text-foreground/60">Click to upload metadata JSON</p>
              {nftMetadata && <p className="text-green-400 text-sm mt-1">Metadata loaded</p>}
            </label>
          </div>
        </div>

        <Button type="submit" disabled={loading || !publicKey || !collectionImage} className="w-full">
          {loading ? 'Creating Collection...' : 'Create NFT Collection'}
        </Button>
      </form>
    </Card>
  );
}
