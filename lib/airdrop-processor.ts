/**
 * Parses CSV data from airdrop uploads
 */
export interface AirdropRecipient {
  wallet: string;
  amount: string;
}

export function parseAirdropCSV(csvData: string): AirdropRecipient[] {
  const lines = csvData.trim().split('\n');
  const recipients: AirdropRecipient[] = [];

  for (let i = 1; i < lines.length; i++) {
    const line = lines[i].trim();
    if (!line) continue;

    const [wallet, amount] = line.split(',').map(x => x.trim());

    if (!wallet || !amount) {
      throw new Error(`Invalid CSV format at line ${i + 1}`);
    }

    // Validate Solana address format (base58, ~44 chars)
    if (!isValidSolanaAddress(wallet)) {
      throw new Error(`Invalid Solana address at line ${i + 1}: ${wallet}`);
    }

    recipients.push({ wallet, amount });
  }

  return recipients;
}

/**
 * Validates Solana address format
 */
export function isValidSolanaAddress(address: string): boolean {
  // Base58 alphabet
  const base58Alphabet = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz';
  
  if (address.length < 32 || address.length > 44) return false;

  for (const char of address) {
    if (!base58Alphabet.includes(char)) {
      return false;
    }
  }

  return true;
}

/**
 * Groups recipients for batch processing
 */
export function batchAirdropRecipients(
  recipients: AirdropRecipient[],
  batchSize: number = 100
): AirdropRecipient[][] {
  const batches: AirdropRecipient[][] = [];

  for (let i = 0; i < recipients.length; i += batchSize) {
    batches.push(recipients.slice(i, i + batchSize));
  }

  return batches;
}

/**
 * Calculates total airdrop amount
 */
export function calculateTotalAirdropAmount(recipients: AirdropRecipient[]): string {
  const total = recipients.reduce((sum, recipient) => {
    return sum + parseFloat(recipient.amount);
  }, 0);

  return total.toString();
}

/**
 * Validates airdrop data before processing
 */
export interface AirdropValidationResult {
  valid: boolean;
  errors: string[];
  recipientCount: number;
  totalAmount: string;
}

export function validateAirdropData(
  csvData: string,
  tokenMint: string,
  amountPerRecipient: string
): AirdropValidationResult {
  const errors: string[] = [];

  // Validate token mint
  if (!tokenMint || tokenMint.length < 32) {
    errors.push('Invalid token mint address');
  }

  // Validate amount
  const amount = parseFloat(amountPerRecipient);
  if (isNaN(amount) || amount <= 0) {
    errors.push('Amount must be positive');
  }

  // Parse and validate CSV
  let recipients: AirdropRecipient[] = [];
  try {
    recipients = parseAirdropCSV(csvData);
  } catch (error) {
    errors.push(error instanceof Error ? error.message : 'Invalid CSV format');
  }

  // Validate recipient count
  if (recipients.length === 0) {
    errors.push('No valid recipients found');
  }

  if (recipients.length > 10000) {
    errors.push('Too many recipients (max 10,000)');
  }

  const totalAmount = calculateTotalAirdropAmount(recipients);
  const total = parseFloat(totalAmount);

  return {
    valid: errors.length === 0,
    errors,
    recipientCount: recipients.length,
    totalAmount: total.toFixed(6),
  };
}
