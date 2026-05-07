import { Connection, PublicKey, Keypair, Transaction, SystemProgram } from '@solana/web3.js';
import { createInitializeMintInstruction, getMinimumBalanceForRentExemptMint, MINT_SIZE, TOKEN_PROGRAM_ID, createAssociatedTokenAccountInstruction, getAssociatedTokenAddressSync, createMintToInstruction } from '@solana/spl-token';
import { createMetadataAccountV3 } from '@metaplex-foundation/mpl-token-metadata';
import { createUmi } from '@metaplex-foundation/umi-bundle-defaults';
import { signerIdentity, publicKey } from '@metaplex-foundation/umi';

const NETWORK = process.env.NEXT_PUBLIC_SOLANA_NETWORK || 'devnet';
const RPC_URL = process.env.NEXT_PUBLIC_SOLANA_RPC_URL || `https://api.${NETWORK}.solana.com`;

export interface CreateTokenParams {
  name: string;
  symbol: string;
  decimals: number;
  initialSupply: string;
  description?: string;
  userPublicKey: string;
}

export async function createTokenTransaction(params: CreateTokenParams) {
  const connection = new Connection(RPC_URL, 'confirmed');
  const { name, symbol, decimals, initialSupply, userPublicKey } = params;

  const userPubkey = new PublicKey(userPublicKey);
  const mintKeypair = Keypair.generate();
  const lamports = await getMinimumBalanceForRentExemptMint(connection);

  const tx = new Transaction();

  // Create mint account
  tx.add(
    SystemProgram.createAccount({
      fromPubkey: userPubkey,
      newAccountPubkey: mintKeypair.publicKey,
      space: MINT_SIZE,
      lamports,
      programId: TOKEN_PROGRAM_ID,
    })
  );

  // Initialize mint
  tx.add(
    createInitializeMintInstruction(
      mintKeypair.publicKey,
      decimals,
      userPubkey,
      userPubkey
    )
  );

  // Create associated token account
  const associatedTokenAddress = getAssociatedTokenAddressSync(
    mintKeypair.publicKey,
    userPubkey
  );

  tx.add(
    createAssociatedTokenAccountInstruction(
      userPubkey,
      associatedTokenAddress,
      userPubkey,
      mintKeypair.publicKey
    )
  );

  // Mint tokens
  const supply = BigInt(initialSupply) * BigInt(Math.pow(10, decimals));
  tx.add(
    createMintToInstruction(
      mintKeypair.publicKey,
      associatedTokenAddress,
      userPubkey,
      supply
    )
  );

  // Serialize transaction for signing
  const txBuffer = tx.serialize({ requireAllSignatures: false });

  return {
    mintAddress: mintKeypair.publicKey.toString(),
    associatedTokenAddress: associatedTokenAddress.toString(),
    transaction: txBuffer.toString('base64'),
  };
}
