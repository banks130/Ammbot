# Token Launcher - Solana No-Code Token Creation Platform

A modern web-based platform for creating and deploying Solana tokens and NFTs without writing any code. Built with Next.js 15, React, and Solana Web3.js.

## Features

- **🪙 Token Creation**: Deploy SPL tokens with custom metadata, supply, and decimals
- **🎨 No-Code Interface**: Intuitive form-based UI - no programming required
- **⚡ Instant Deployment**: Launch tokens directly from your Solana wallet
- **💼 Dashboard**: Track all your created tokens in one place
- **🔐 Wallet Integration**: Connect via Phantom, Solflare, or other Solana wallets
- **📊 Token Management**: View token details, mint addresses, and deployment status

## Tech Stack

- **Frontend**: Next.js 15, React 19, TypeScript, Tailwind CSS
- **Blockchain**: Solana Web3.js, SPL Token Program, Metaplex
- **Wallet**: Solana Wallet Adapter
- **Database**: Supabase (PostgreSQL with Row Level Security)
- **Authentication**: Supabase Auth + Wallet-based auth

## Getting Started

### Prerequisites

- Node.js 18+ or yarn/pnpm
- A Solana wallet (Phantom or Solflare recommended)
- Supabase account (optional for full functionality)

### Installation

1. Clone the repository
```bash
git clone https://github.com/banks130/Ammbot.git
cd Ammbot
```

2. Install dependencies
```bash
yarn install
# or
npm install
```

3. Set up environment variables
Create a `.env.local` file:
```env
NEXT_PUBLIC_SUPABASE_URL=your_supabase_url
NEXT_PUBLIC_SUPABASE_ANON_KEY=your_supabase_key
SUPABASE_SERVICE_ROLE_KEY=your_service_role_key
NEXT_PUBLIC_SOLANA_RPC_URL=https://api.devnet.solana.com
NEXT_PUBLIC_SOLANA_NETWORK=devnet
```

4. Run the development server
```bash
yarn dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

## Project Structure

```
├── app/
│   ├── api/
│   │   ├── create-token/        # Token creation endpoint
│   │   └── user-tokens/         # Fetch user tokens endpoint
│   ├── layout.tsx               # Root layout with wallet provider
│   ├── page.tsx                 # Home page
│   └── globals.css              # Global styles
├── components/
│   ├── header.tsx               # App header with wallet connection
│   ├── token-creation-form.tsx  # Form for creating tokens
│   ├── token-dashboard.tsx      # Dashboard showing created tokens
│   └── wallet-provider.tsx      # Solana wallet context provider
├── lib/
│   ├── supabase.ts              # Supabase client setup
│   └── solana-token-utils.ts    # Token creation utilities
├── supabase/
│   └── migrations/
│       └── 001_create_schema.sql # Database schema
├── package.json
└── tsconfig.json
```

## Key Components

### TokenCreationForm
Handles token creation with form validation using React Hook Form and Zod:
- Token name, symbol, decimals, supply
- Optional description
- Wallet connection required

### Header
Displays app title and wallet connection button using Solana Wallet Adapter.

### TokenDashboard
Shows all tokens created by the connected wallet with details like:
- Token name and symbol
- Mint address
- Decimals and supply
- Creation date

### WalletContextProvider
Sets up Solana wallet connection with support for Phantom and Solflare wallets on Devnet.

## Database Schema

### profiles
- `id`: User ID (references auth.users)
- `wallet_address`: Connected Solana wallet address
- `created_at`, `updated_at`: Timestamps

### tokens
- `id`: Unique token ID
- `user_id`: Token creator
- `mint_address`: On-chain token mint address
- `name`, `symbol`, `decimals`, `initial_supply`: Token details
- `description`, `logo_url`: Optional metadata
- `created_at`, `updated_at`: Timestamps

### deployments
- `id`: Deployment record ID
- `token_id`: Reference to created token
- `transaction_signature`: Solana transaction signature
- `status`: Deployment status (pending, success, failed)
- `network`: Deployment network (devnet, mainnet-beta)

## API Routes

### POST /api/create-token
Create a new token
```json
{
  "name": "My Token",
  "symbol": "MYT",
  "decimals": 6,
  "initialSupply": "1000000",
  "description": "Optional description",
  "publicKey": "user_wallet_address"
}
```

### GET /api/user-tokens
Fetch user's created tokens
```
?wallet=user_wallet_address
```

## Development

### Available Scripts

```bash
# Start development server
yarn dev

# Build for production
yarn build

# Run production build
yarn start

# Run linter
yarn lint

# Legacy CLI commands
yarn cli              # Run original volume bot
yarn gather           # Run gather script
```

## Environment Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `NEXT_PUBLIC_SUPABASE_URL` | Supabase project URL | `https://xxx.supabase.co` |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Supabase anonymous key | `eyJ...` |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase service role key | `eyJ...` |
| `NEXT_PUBLIC_SOLANA_RPC_URL` | Solana RPC endpoint | `https://api.devnet.solana.com` |
| `NEXT_PUBLIC_SOLANA_NETWORK` | Solana network | `devnet` or `mainnet-beta` |

## Usage

1. **Connect Wallet**: Click "Connect Wallet" in the top right and select your Solana wallet
2. **Create Token**: Fill in token details (name, symbol, decimals, supply)
3. **Deploy**: Click "Create Token" and approve the transaction in your wallet
4. **View Tokens**: Switch to "My Tokens" tab to see all created tokens
5. **Copy Address**: Click on a token to copy its mint address

## Security

- Private keys stay in user's wallet (never sent to server)
- Row Level Security (RLS) policies enforce user data isolation
- Transactions are signed by user's wallet
- All API calls validate user authentication
- Environment variables are server-side only

## Roadmap

### Phase 1 (Current)
- ✅ Token creation
- ✅ Wallet integration
- ✅ Token dashboard
- ✅ Database setup

### Phase 2
- [ ] NFT collection creation
- [ ] Liquidity pool integration
- [ ] Token burning
- [ ] Metadata updates

### Phase 3
- [ ] Airdrop tool
- [ ] Token staking
- [ ] Governance tokens
- [ ] Analytics dashboard

## Contributing

Contributions are welcome! Please follow these steps:

1. Create a feature branch (`git checkout -b feature/amazing-feature`)
2. Commit your changes (`git commit -m 'Add amazing feature'`)
3. Push to the branch (`git push origin feature/amazing-feature`)
4. Open a Pull Request

## License

This project is open source and available under the MIT License.

## Support

For issues, questions, or feature requests, please open an issue on GitHub or contact the development team.

## Disclaimer

This platform interacts with blockchain technology and real tokens. Users are responsible for:
- Understanding token economics and risks
- Verifying token details before deployment
- Managing their private keys securely
- Complying with applicable regulations

## Resources

- [Solana Documentation](https://docs.solana.com/)
- [SPL Token Program](https://spl.solana.com/token)
- [Solana Wallet Adapter](https://github.com/solana-labs/wallet-adapter)
- [Next.js Documentation](https://nextjs.org/docs)
- [Supabase Documentation](https://supabase.com/docs)
