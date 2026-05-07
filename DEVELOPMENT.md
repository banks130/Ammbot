# Development & Testing Guide

## Local Development

### Setup

```bash
# Install dependencies
npm install
# or
yarn install

# Create .env.local
cp .env.example .env.local
# Edit .env.local with your configuration
```

### Running the Dev Server

```bash
npm run dev
# or
yarn dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

### Building for Production

```bash
npm run build
npm start
```

## Testing Checklist

### Wallet Connection
- [ ] Can connect Phantom wallet
- [ ] Can connect Solflare wallet
- [ ] Wallet address displays correctly
- [ ] Can disconnect wallet

### Token Creation
- [ ] Form validation works (empty fields show errors)
- [ ] Can create token with valid inputs
- [ ] Token appears in My Tokens tab after creation
- [ ] Mint address is displayed and copyable
- [ ] Error handling works for invalid data
- [ ] Button disabled when wallet not connected

### Token Dashboard
- [ ] Shows "Connect wallet" message when not connected
- [ ] Shows "No tokens" message when none exist
- [ ] Displays all created tokens
- [ ] Copy button works (shows confirmation)
- [ ] External link opens Solscan correctly
- [ ] Token details are accurate

### UI/UX
- [ ] Form inputs are accessible
- [ ] Error messages are clear
- [ ] Success messages appear correctly
- [ ] Loading states show spinner
- [ ] Responsive on mobile devices
- [ ] Buttons are properly disabled/enabled

### API Routes
- [ ] POST /api/create-token returns correct response
- [ ] GET /api/user-tokens works correctly
- [ ] Error handling returns proper error messages
- [ ] Input validation prevents invalid data

## Environment Variables

Required for development:

```env
NEXT_PUBLIC_SUPABASE_URL=
NEXT_PUBLIC_SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=
NEXT_PUBLIC_SOLANA_RPC_URL=https://api.devnet.solana.com
NEXT_PUBLIC_SOLANA_NETWORK=devnet
```

## Debugging

### Console Logs

The app uses `console.error()` for errors and `console.log()` for debugging.

View logs:
- **Browser**: Open DevTools (F12) → Console tab
- **Server**: Check terminal output

### Common Issues

**Issue**: "Cannot find module '@solana/wallet-adapter-react'"
- **Solution**: Run `npm install` to ensure all dependencies are installed

**Issue**: Wallet button not showing
- **Solution**: Check that WalletContextProvider is wrapping your app

**Issue**: API returns 400 error
- **Solution**: Check that required fields are provided and valid

### Testing with Different Wallets

The app supports:
- **Phantom**: https://phantom.app/
- **Solflare**: https://solflare.com/

To test multiple wallets:
1. Create separate browser profiles
2. Install different wallet extensions in each
3. Test switching between them

## Performance Testing

### Build Analysis

```bash
npm run build
# Check build size and time
```

### Lighthouse

1. Open DevTools
2. Go to Lighthouse tab
3. Run audit
4. Target: >90 score

## Deployment Testing

### Staging Deployment

```bash
# Deploy to Vercel staging
vercel --prod
```

### Production Deployment

```bash
# Deploy to production
vercel
```

## Troubleshooting

### Build Fails

```bash
# Clear cache and rebuild
rm -rf .next
npm run build
```

### Dev Server Crashes

```bash
# Kill process on port 3000
lsof -ti:3000 | xargs kill -9
# Restart dev server
npm run dev
```

### TypeScript Errors

```bash
# Check types
npx tsc --noEmit
```

## Automated Testing (Future)

Recommended setup:

```bash
npm install --save-dev jest @testing-library/react
npm install --save-dev @testing-library/jest-dom
```

Example test:
```typescript
import { render, screen } from '@testing-library/react';
import { Header } from '@/components/header';

describe('Header', () => {
  it('displays token launcher title', () => {
    render(<Header />);
    expect(screen.getByText(/Token Launcher/i)).toBeInTheDocument();
  });
});
```

## Performance Monitoring

### Key Metrics to Watch

- **First Contentful Paint (FCP)**: < 1.5s
- **Largest Contentful Paint (LCP)**: < 2.5s
- **Cumulative Layout Shift (CLS)**: < 0.1

Monitor at:
- https://web.dev/vitals/
- https://pagespeed.web.dev/

## Security Testing

- [ ] No sensitive keys in client-side code
- [ ] All API inputs validated
- [ ] CORS headers configured correctly
- [ ] Rate limiting in place for API routes
- [ ] No XSS vulnerabilities
- [ ] HTTPS enforced in production

## Release Checklist

Before deploying to production:

- [ ] All tests pass
- [ ] TypeScript builds without errors
- [ ] Environment variables configured
- [ ] Wallet adapters tested
- [ ] API routes working correctly
- [ ] UI responsive on mobile
- [ ] Documentation updated
- [ ] Security audit completed
- [ ] Performance acceptable
- [ ] Error handling comprehensive
