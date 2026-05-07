import { PublicKey } from '@solana/web3.js';

/**
 * NFT metadata for Solana Metaplex
 */
export interface NFTMetadata {
  name: string;
  symbol: string;
  description: string;
  image: string;
  externalUrl?: string;
  attributes?: Record<string, any>[];
  royaltyPercentage?: number;
  royaltyBasisPoints?: number;
  creators?: Array<{
    address: string;
    share: number;
    verified: boolean;
  }>;
}

/**
 * Generates Metaplex-compliant metadata JSON
 */
export function generateNFTMetadata(
  name: string,
  symbol: string,
  imageUri: string,
  description: string,
  royaltyPercentage: number = 5,
  creatorAddress?: string
): NFTMetadata {
  const royaltyBasisPoints = Math.round(royaltyPercentage * 100);

  return {
    name,
    symbol,
    description,
    image: imageUri,
    royaltyPercentage,
    royaltyBasisPoints,
    creators: creatorAddress
      ? [
          {
            address: creatorAddress,
            share: 100,
            verified: false,
          },
        ]
      : undefined,
    attributes: [
      {
        trait_type: 'collection',
        value: symbol,
      },
      {
        trait_type: 'created',
        value: new Date().toISOString(),
      },
    ],
  };
}

/**
 * Validates NFT metadata
 */
export interface MetadataValidationResult {
  valid: boolean;
  errors: string[];
}

export function validateNFTMetadata(metadata: NFTMetadata): MetadataValidationResult {
  const errors: string[] = [];

  if (!metadata.name || metadata.name.trim().length === 0) {
    errors.push('Collection name is required');
  }

  if (metadata.name && metadata.name.length > 32) {
    errors.push('Name must be 32 characters or less');
  }

  if (!metadata.symbol || metadata.symbol.trim().length === 0) {
    errors.push('Symbol is required');
  }

  if (metadata.symbol && metadata.symbol.length > 10) {
    errors.push('Symbol must be 10 characters or less');
  }

  if (!metadata.description || metadata.description.trim().length === 0) {
    errors.push('Description is required');
  }

  if (!metadata.image || !isValidImageUri(metadata.image)) {
    errors.push('Valid image URI is required');
  }

  if (metadata.royaltyPercentage !== undefined) {
    if (metadata.royaltyPercentage < 0 || metadata.royaltyPercentage > 100) {
      errors.push('Royalty percentage must be between 0 and 100');
    }
  }

  if (metadata.creators) {
    for (const creator of metadata.creators) {
      if (!isValidPublicKey(creator.address)) {
        errors.push(`Invalid creator address: ${creator.address}`);
      }
      if (creator.share < 0 || creator.share > 100) {
        errors.push('Creator share must be between 0 and 100');
      }
    }
  }

  return {
    valid: errors.length === 0,
    errors,
  };
}

/**
 * Validates image URI format
 */
function isValidImageUri(uri: string): boolean {
  try {
    // Allow IPFS, Arweave, or HTTPS URLs
    if (uri.startsWith('ipfs://')) return true;
    if (uri.startsWith('ar://')) return true;
    const url = new URL(uri);
    return url.protocol === 'https:' || url.protocol === 'http:';
  } catch {
    return false;
  }
}

/**
 * Validates Solana public key format
 */
function isValidPublicKey(key: string): boolean {
  try {
    new PublicKey(key);
    return true;
  } catch {
    return false;
  }
}

/**
 * Converts image file to data URL or uploads to storage
 */
export async function processNFTImage(file: File): Promise<string> {
  // In production: Upload to Arweave, Pinata, or similar
  // For now: Return data URL
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      resolve(reader.result as string);
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}
