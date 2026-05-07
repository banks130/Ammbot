# Ammbot - Solana Token Launcher

A comprehensive Solana token creation platform combining CLI tools and a modern web interface.

## Quick Links

- [📖 Token Launcher Documentation](./TOKEN_LAUNCHER_README.md) - Web platform for creating tokens
- [🤖 Volume Bot Documentation](./README.md) - Original CLI trading bot

## Projects

### Token Launcher (New)
A no-code platform for creating Solana tokens and NFTs. See [TOKEN_LAUNCHER_README.md](./TOKEN_LAUNCHER_README.md) for full documentation.

```bash
npm run dev        # Start web server
npm run build      # Build for production
npm run start      # Run production server
```

### Volume Bot (Legacy)
The original CLI-based Solana trading bot. See [README.md](./README.md) for details.

```bash
npm run cli        # Run volume bot
npm run gather     # Run gather script
```

## Environment Setup

Create a `.env.local` file with:

```env
# Supabase
NEXT_PUBLIC_SUPABASE_URL=your_url
NEXT_PUBLIC_SUPABASE_ANON_KEY=your_key
SUPABASE_SERVICE_ROLE_KEY=your_key

# Solana
NEXT_PUBLIC_SOLANA_RPC_URL=https://api.devnet.solana.com
NEXT_PUBLIC_SOLANA_NETWORK=devnet

# Legacy Bot (optional)
PRIVATE_KEY=your_key
TOKEN_MINT=token_address
```

## Getting Started

1. Install dependencies: `yarn install`
2. Set up environment variables
3. Run development server: `yarn dev`
4. Open http://localhost:3000

## Stack

- **Frontend**: Next.js 15, React 19, TypeScript, Tailwind CSS
- **Blockchain**: Solana Web3.js, SPL Token
- **Database**: Supabase PostgreSQL
- **Wallet**: Solana Wallet Adapter

## License

MIT

## Support

For issues or questions, please check the relevant documentation or open an issue.
