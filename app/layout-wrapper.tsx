import { WalletContextProvider } from '@/components/wallet-provider';
import { ReactNode } from 'react';

export default function RootLayoutWrapper({ children }: { children: ReactNode }) {
  return (
    <WalletContextProvider>
      {children}
    </WalletContextProvider>
  );
}
