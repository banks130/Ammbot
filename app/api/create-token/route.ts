import { NextRequest, NextResponse } from 'next/server';
import { createTokenTransaction } from '@/lib/solana-token-utils';

export const runtime = 'nodejs';

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { name, symbol, decimals, initialSupply, description, publicKey } = body;

    // Validate input
    if (!name || !symbol || decimals === undefined || !initialSupply || !publicKey) {
      return NextResponse.json(
        { message: 'Missing required fields' },
        { status: 400 }
      );
    }

    // Validate types
    if (typeof name !== 'string' || typeof symbol !== 'string' || typeof publicKey !== 'string') {
      return NextResponse.json(
        { message: 'Invalid field types' },
        { status: 400 }
      );
    }

    // Validate publicKey format
    try {
      // Just verify it's a valid Solana address format
      if (publicKey.length < 32) {
        throw new Error('Invalid public key');
      }
    } catch {
      return NextResponse.json(
        { message: 'Invalid public key format' },
        { status: 400 }
      );
    }

    // Create token transaction
    const tokenData = await createTokenTransaction({
      name,
      symbol: symbol.toUpperCase(),
      decimals: Number(decimals),
      initialSupply,
      description: description || '',
      userPublicKey: publicKey,
    });

    // In a real implementation, we would:
    // 1. Store the token metadata in Supabase
    // 2. Return the transaction for user to sign
    // 3. Handle the signed transaction and store the signature

    return NextResponse.json({
      success: true,
      data: {
        mintAddress: tokenData.mintAddress,
        transaction: tokenData.transaction,
        associatedTokenAddress: tokenData.associatedTokenAddress,
      },
      signature: `Token ${symbol} prepared for deployment`,
    });
  } catch (error) {
    console.error('API Error:', error);
    const errorMessage = error instanceof Error ? error.message : 'Failed to create token';
    return NextResponse.json(
      {
        message: errorMessage,
      },
      { status: 500 }
    );
  }
}

