# Token Launcher - Getting Started Guide

Welcome to Token Launcher! This guide will walk you through creating your first Solana token.

## Prerequisites

- **Solana Wallet**: Download [Phantom](https://phantom.app/) or [Solflare](https://solflare.com/)
- **SOL Tokens**: Get some devnet SOL for transaction fees
  - Use the [Solana Faucet](https://faucet.solana.com/)
  - Run: `solana airdrop 2 <your_wallet_address> --url devnet`

## Step-by-Step: Creating Your First Token

### 1. Connect Your Wallet

1. Go to [Token Launcher](https://localhost:3000)
2. Click the "Connect Wallet" button in the top right
3. Select your wallet (Phantom or Solflare)
4. Approve the connection in your wallet

### 2. Fill in Token Details

In the "Create Token" tab, fill in the following:

| Field | Description | Example |
|-------|-------------|---------|
| **Token Name** | The full name of your token | "My Amazing Token" |
| **Symbol** | Short ticker symbol (uppercase) | "MAT" |
| **Decimals** | How many decimal places (0-18) | 6 |
| **Initial Supply** | Number of tokens to mint | 1000000 |
| **Description** (optional) | What is your token for? | "A utility token for..." |

### 3. Create Your Token

1. Review your token details
2. Click "Create Token"
3. Approve the transaction in your wallet
4. Wait for confirmation (usually 10-30 seconds)
5. Copy your token's mint address

### 4. View Your Token

1. Switch to the "My Tokens" tab
2. You'll see all tokens you've created
3. Click the copy icon to copy the mint address
4. Click the external link icon to view on Solscan

## Understanding Token Parameters

### Decimals
- **Common values**: 6, 8, 9, 18
- **Determines**: How small the smallest unit is
- **Example**: With 6 decimals, 1,000,000 supply = 1 token per unit

### Supply
- **What it means**: Total number of tokens that will exist
- **Can't be changed**: Supply is fixed at creation
- **Format**: Use whole numbers (no decimals in the field)

### Symbol
- **Must be unique**: Each symbol is only for one token
- **Usually uppercase**: Convention followed by most tokens
- **Length**: 1-10 characters recommended

## Common Issues & Solutions

### "Insufficient SOL"
- **Problem**: You don't have enough SOL for transaction fees
- **Solution**: Request devnet SOL using the [Solana Faucet](https://faucet.solana.com/)

### "Transaction Timeout"
- **Problem**: The RPC endpoint is slow or overloaded
- **Solution**: Wait a moment and try again, or use a different time

### "Wallet not connecting"
- **Problem**: Wallet extension is not properly installed
- **Solution**: 
  1. Check browser extension is enabled
  2. Try a different browser
  3. Reinstall the wallet extension

## Token Economics

### Divisibility
If you create a token with:
- **Name**: "MyToken"
- **Supply**: 1,000,000
- **Decimals**: 6

The smallest unit you can trade is 0.000001 MyToken (1 token / 1,000,000).

### Maximum Supply
There's no hard limit on supply, but consider:
- Very large supplies may cause precision issues
- Most tokens use 6-9 decimals
- Bitcoin uses 8 decimals with 21 million supply

## Next Steps

After creating your token:

1. **Deploy a Liquidity Pool**: Use Raydium or Jupiter to enable trading
2. **Add Metadata**: Update token image and description
3. **Distribute Tokens**: Send tokens to community members
4. **Create a Community**: Build a Discord or Telegram group

## Useful Links

- **Solscan**: https://solscan.io/ - View token transactions
- **Solana CLI**: https://docs.solana.com/cli - Command-line tools
- **SPL Token Program**: https://spl.solana.com/token - Technical docs
- **Raydium**: https://raydium.io/ - Create liquidity pools
- **Jupiter**: https://jup.ag/ - Token swap protocol

## Security Best Practices

1. **Never share your private key**: We never ask for it
2. **Always approve transactions**: Review before signing
3. **Double-check addresses**: Copy addresses, don't type them
4. **Use hardware wallets**: For large amounts, use a hardware wallet
5. **Verify before trading**: Check mint address before trading tokens

## Support

If you encounter issues:

1. Check the [Documentation](./TOKEN_LAUNCHER_README.md)
2. Review common issues above
3. Open an issue on [GitHub](https://github.com/banks130/Ammbot)
4. Join our [Discord community](#) (coming soon)

## Advanced: Command Line

If you prefer CLI tools:

```bash
# View token metadata
solana token-metadata get <mint_address>

# Check token supply
spl-token supply <mint_address>

# Transfer tokens
spl-token transfer <token_address> <amount> <recipient_address>
```

Good luck creating your token! 🚀
