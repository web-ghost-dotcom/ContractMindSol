import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import { SolanaWalletProvider } from "@/providers/SolanaWalletProvider";
import { ToastProvider } from "@/hooks/useToast";
import PaymentModalProvider from "@/components/ui/PaymentModalProvider";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "ContractMind - AI-Powered Smart Contract Interface",
  description: "Natural language interface for blockchain interactions",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body
        className={`${geistSans.variable} ${geistMono.variable} antialiased`}
      >
        <SolanaWalletProvider>
          <ToastProvider>
            {children}
            <PaymentModalProvider />
          </ToastProvider>
        </SolanaWalletProvider>
      </body>
    </html>
  );
}
