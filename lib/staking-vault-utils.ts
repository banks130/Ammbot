import { Connection, PublicKey, SystemProgram, Transaction, LAMPORTS_PER_SOL, AccountMeta } from '@solana/web3.js';
import { TOKEN_PROGRAM_ID, createInitializeMintInstruction, MINT_SIZE, getMinimumBalanceForRentExemptMint } from '@solana/spl-token';

/**
 * Staking vault configuration
 */
export interface StakingVaultConfig {
  tokenMint: PublicKey;
  rewardMint: PublicKey;
  authority: PublicKey;
  rewardRate: number; // APY as percentage (e.g., 50 for 50% APY)
  lockPeriod: number; // in seconds
  totalRewardSupply?: string;
}

/**
 * Creates a staking vault Program Derived Address (PDA)
 */
export function createStakingVaultPDA(
  tokenMint: PublicKey,
  programId: PublicKey = new PublicKey('Stake11111111111111111111111111111111111111')
): [PublicKey, number] {
  return PublicKey.findProgramAddressSync(
    [Buffer.from('staking_vault'), tokenMint.toBuffer()],
    programId
  );
}

/**
 * Calculates reward amount based on APY and staking duration
 */
export function calculateRewards(
  stakedAmount: number,
  apyPercentage: number,
  stakingDurationSeconds: number
): number {
  const stakingDurationYears = stakingDurationSeconds / (365.25 * 24 * 60 * 60);
  const rewards = stakedAmount * (apyPercentage / 100) * stakingDurationYears;
  return rewards;
}

/**
 * Validates staking configuration
 */
export interface StakingValidationResult {
  valid: boolean;
  errors: string[];
}

export function validateStakingConfig(config: Partial<StakingVaultConfig>): StakingValidationResult {
  const errors: string[] = [];

  if (!config.tokenMint) {
    errors.push('Token mint is required');
  }

  if (!config.authority) {
    errors.push('Authority wallet is required');
  }

  if (config.rewardRate === undefined || config.rewardRate < 0 || config.rewardRate > 1000) {
    errors.push('Reward rate must be between 0 and 1000%');
  }

  if (!config.lockPeriod || config.lockPeriod <= 0) {
    errors.push('Lock period must be greater than 0');
  }

  const maxLockPeriod = 365 * 24 * 60 * 60 * 4; // 4 years
  if (config.lockPeriod && config.lockPeriod > maxLockPeriod) {
    errors.push('Lock period cannot exceed 4 years');
  }

  return {
    valid: errors.length === 0,
    errors,
  };
}

/**
 * Builds staking vault initialization instruction
 */
export async function buildStakingVaultInstruction(
  connection: Connection,
  config: StakingVaultConfig
) {
  const [vaultPDA] = createStakingVaultPDA(config.tokenMint);

  // Vault state data
  const vaultState = {
    authority: config.authority,
    tokenMint: config.tokenMint,
    rewardRate: config.rewardRate,
    lockPeriod: config.lockPeriod,
    totalStaked: BigInt(0),
    totalRewardsPaid: BigInt(0),
  };

  // Create vault account if it doesn't exist
  const vaultAccount = await connection.getAccountInfo(vaultPDA);
  
  if (!vaultAccount) {
    const rent = await connection.getMinimumBalanceForRentExemption(256);
    
    return {
      instruction: {
        keys: [
          { pubkey: vaultPDA, isSigner: false, isWritable: true },
          { pubkey: config.authority, isSigner: true, isWritable: true },
          { pubkey: SystemProgram.programId, isSigner: false, isWritable: false },
        ],
        programId: new PublicKey('11111111111111111111111111111111'),
        data: Buffer.from([]),
      },
      vaultAddress: vaultPDA.toString(),
      vaultState,
    };
  }

  return {
    vaultAddress: vaultPDA.toString(),
    vaultState,
  };
}

/**
 * Calculates APY given reward rate configuration
 */
export function calculateAPY(
  dailyRewardPercentage: number,
  compoundingFrequency: number = 365
): number {
  const apy = ((1 + dailyRewardPercentage / 100) ** compoundingFrequency - 1) * 100;
  return apy;
}

/**
 * Estimates time to reach target reward
 */
export function estimateRewardTime(
  stakedAmount: number,
  targetReward: number,
  apyPercentage: number
): number {
  const yearsSqrt = targetReward / (stakedAmount * (apyPercentage / 100));
  return yearsSqrt * 365.25 * 24 * 60 * 60; // in seconds
}
