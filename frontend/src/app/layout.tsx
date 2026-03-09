import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "LACE: Learning, Adaptive Compliance Engine",
  description: "Automated KYC verification, AML monitoring and alerting",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="light" suppressHydrationWarning>
      <head>
        <link
          href="https://fonts.googleapis.com/css2?family=Ubuntu:wght@300;400;500;700&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="text-slate-900 antialiased" suppressHydrationWarning>
        {children}
      </body>
    </html>
  );
}
