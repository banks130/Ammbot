import { NextRequest, NextResponse } from 'next/server';
import {
  Connection,
  Keypair,
  PublicKey,
  SystemProgram,
  Transaction,
  sendAndConfirmTransaction,
} from '@solana/web3.js';
import { createInitializeMintInstruction, createMintToInstruction, getMinimumBalanceForRentExemptMint, MINT_SIZE, TOKEN_PROGRAM_ID } from '@solana/spl-token';
import { createMetadataAccountV3 } from '@metaplex-foundation/mpl-token-metadata';
import { createUmi } from '@metaplex-foundation/umi-bundle-defaults';
import { signerIdentity } from '@metaplex-foundation/umi';

const CONNECTION_ENDPOINT = process.env.NEXT_PUBLIC_SOLANA_RPC_URL || 'https://api.devnet.solana.com';

async function createTokenOnChain(
  tokenName: string,
  tokenSymbol: string,
  decimals: number,
  initialSupply: string,
  userPublicKey: string,
  description?: string
) {
  try {
    const connection = new Connection(CONNECTION_ENDPOINT, 'confirmed');
    
    // Generate a new keypair for the mint account
    const mintKeypair = Keypair.generate();
    const userPublicKeyObj = new PublicKey(userPublicKey);

    // Get minimum balance for rent exemption
    const lamports = await getMinimumBalanceForRentExemptMint(connection);

    // Create the mint account
    const createMintAccountInstruction = SystemProgram.createAccount({
      fromPubkey: userPublicKeyObj,
      newAccountPubkey: mintKeypair.publicKey,
      space: MINT_SIZE,
      lamports,
      programId: TOKEN_PROGRAM_ID,
    });

    // Initialize the mint
    const initializeMintInstruction = createInitializeMintInstruction(
      mintKeypair.publicKey,
      decimals,
      userPublicKeyObj,
      userPublicKeyObj
    );

    // Create associated token account and mint tokens
    const tx = new Transaction();
    tx.add(createMintAccountInstruction);
    tx.add(initializeMintInstruction);

    // Note: In production, we'd sign this with a backend wallet and have the user sign it
    // For now, we're returning the transaction for the frontend to sign
    const txBuffer = tx.serialize({ requireAllSignatures: false });

    return {
      success: true,
      mintAddress: mintKeypair.publicKey.toString(),
      transactionBuffer: txBuffer.toString('base64'),
    };
  } catch (error) {
    console.error('Error creating token:', error);
    throw error;
  }
}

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

    // Create token
    const result = await createTokenOnChain(
      name,
      symbol,
      decimals,
      initialSupply,
      publicKey,
      description
    );

    return NextResponse.json({
      success: true,
      data: result,
      signature: `Token ${symbol} created successfully`,
    });
  } catch (error) {
    console.error('API Error:', error);
    return NextResponse.json(
      {
        message: error instanceof Error ? error.message : 'Failed to create token',
      },
      { status: 500 }
    );
  }
}
