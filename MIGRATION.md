# Migration Guide: From CLI to Web Platform

This document explains how the Ammbot project has evolved and how to use both components.

## What Changed?

The Ammbot project has been transformed from a pure CLI tool into a fullstack web application while maintaining backward compatibility with the original CLI tools.

## Project Structure

```
ammbot/
├── app/                          # Next.js 15 web application
│   ├── api/                     # API routes
│   ├── layout.tsx               # Root layout with wallet provider
│   └── page.tsx                 # Home page
├── components/                  # React components
│   ├── header.tsx
│   ├── token-creation-form.tsx
│   ├── token-dashboard.tsx
│   ├── wallet-provider.tsx
│   └── ui.tsx
├── lib/                         # Utility functions
│   ├── supabase.ts
│   └── solana-token-utils.ts
├── hooks/                       # Custom React hooks
│   └── use-token-creation.ts
├── supabase/                    # Database migrations
│   └── migrations/
├── index.js                     # Original CLI entry (legacy)
├── gather.js                    # Original gather script (legacy)
├── constants/                   # Original CLI constants (legacy)
├── utils/                       # Original CLI utilities (legacy)
└── executor/                    # Original CLI executor (legacy)
```

## Running the Web Platform

### First Time Setup

```bash
# 1. Install dependencies
npm install
# or
yarn install

# 2. Copy environment template
cp .env.example .env.local

# 3. Configure environment variables
# Edit .env.local with your Supabase and Solana credentials
```

### Development

```bash
# Start development server
npm run dev

# Open browser to http://localhost:3000
```

### Production

```bash
# Build for production
npm run build

# Start production server
npm start
```

## Using the Original CLI Tools

The original CLI tools are still available:

```bash
# Run volume bot
npm run cli

# Run gather script
npm run gather
```

## Migration Path

### Phase 1: Web Platform (Current)
- Token creation UI ✓
- Wallet authentication ✓
- Token dashboard ✓
- Database schema ✓

### Phase 2: Enhanced Features (Coming)
- NFT collection creation
- Liquidity pool integration
- Token burning/management
- Metadata updates
- Airdrop tools

### Phase 3: Legacy CLI Deprecation (Future)
- Original CLI tools may be archived
- Full migration to web platform

## Database Setup

### Automatic Setup

When you set up Supabase:

1. Run migrations to create tables:
```bash
# Using Supabase CLI
supabase migration up
```

2. Or manually execute SQL:
```sql
-- Run contents of supabase/migrations/001_create_schema.sql
-- in your Supabase SQL editor
```

### Manual Database Setup

If using a different database:

1. Create tables based on schema in `supabase/migrations/001_create_schema.sql`
2. Update connection string in `.env.local`
3. Test API routes

## Configuration Comparison

### Web Platform (.env.local)
```env
NEXT_PUBLIC_SUPABASE_URL=...
NEXT_PUBLIC_SUPABASE_ANON_KEY=...
NEXT_PUBLIC_SOLANA_RPC_URL=https://api.devnet.solana.com
```

### CLI Tools (.env)
```env
PRIVATE_KEY=...
TOKEN_MINT=...
INITIAL_BALANCE=100
```

Both configurations can coexist. Keep both `.env.local` and `.env` if using both platforms.

## API Reference

### Token Creation
```
POST /api/create-token
Content-Type: application/json

{
  "name": "My Token",
  "symbol": "MYT",
  "decimals": 6,
  "initialSupply": "1000000",
  "description": "Optional",
  "publicKey": "wallet_address"
}
```

Response:
```json
{
  "success": true,
  "data": {
    "mintAddress": "token_mint_address",
    "transaction": "base64_encoded_transaction",
    "associatedTokenAddress": "token_account_address"
  },
  "signature": "Token MYT prepared for deployment"
}
```

### User Tokens
```
GET /api/user-tokens?wallet=wallet_address
```

Response:
```json
{
  "tokens": [
    {
      "id": "uuid",
      "name": "My Token",
      "symbol": "MYT",
      "decimals": 6,
      "initial_supply": "1000000",
      "mint_address": "token_address",
      "created_at": "2024-05-07T..."
    }
  ]
}
```

## Dependencies Added for Web

```json
{
  "@solana/wallet-adapter-react": "^0.15.35",
  "@solana/wallet-adapter-react-ui": "^0.9.35",
  "react-hook-form": "^7.51.3",
  "zod": "^3.22.4",
  "next": "^15.0.0",
  "tailwindcss": "^3.4.0"
}
```

These don't conflict with CLI dependencies.

## Troubleshooting Migration

### Issue: Dependencies Conflict
**Solution**: Clear node_modules and reinstall
```bash
rm -rf node_modules package-lock.json
npm install
```

### Issue: Database Migration Failed
**Solution**: Check Supabase credentials in .env.local
```bash
# Test connection
npx supabase status
```

### Issue: Can't connect wallet
**Solution**: Ensure WalletContextProvider is in layout
```bash
# Check app/layout.tsx has WalletContextProvider
```

### Issue: CLI tools don't work
**Solution**: Ensure .env file exists for CLI
```bash
# Create .env for CLI
echo "PRIVATE_KEY=..." > .env
```

## Feature Comparison

| Feature | Web Platform | CLI Tools |
|---------|--------------|-----------|
| Token Creation | ✓ | ✗ |
| Wallet UI | ✓ | ✗ |
| Volume Trading | ✗ | ✓ |
| Data Gathering | ✗ | ✓ |
| Dashboard | ✓ | ✗ |
| Programmable | ✗ | ✓ |

## Switching Networks

To switch from Devnet to Mainnet:

1. Update `.env.local`:
```env
NEXT_PUBLIC_SOLANA_NETWORK=mainnet-beta
NEXT_PUBLIC_SOLANA_RPC_URL=https://api.mainnet-beta.solana.com
```

2. Restart dev server
3. Update wallet configuration

## Support & Resources

- [Token Launcher README](./TOKEN_LAUNCHER_README.md) - Web platform docs
- [Getting Started Guide](./GETTING_STARTED.md) - Step-by-step tutorial
- [Development Guide](./DEVELOPMENT.md) - Development & testing
- [Original README](./README.md) - CLI tools documentation

## Summary

The Ammbot project now provides:

1. **Web Platform**: User-friendly interface for token creation
2. **Database**: Persistent storage via Supabase
3. **CLI Tools**: Original automation scripts remain available
4. **Backward Compatible**: Existing CLI workflows still work

Both components can run independently or together. Choose what works for your use case!
