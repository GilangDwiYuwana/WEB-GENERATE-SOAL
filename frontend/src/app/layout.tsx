import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Studio Konten · Generator Soal Main Yuk!",
  description:
    "Ruang kerja editor internal INATECHNO untuk membuat, memeriksa, dan mengekspor soal kuis tebak gambar Main Yuk!",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="id">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link
          rel="preconnect"
          href="https://fonts.gstatic.com"
          crossOrigin="anonymous"
        />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="min-h-screen antialiased text-brand-ink bg-studio-bg">
        <a href="#konten-utama" className="skip-link">
          Lewati ke konten utama
        </a>
        {children}
      </body>
    </html>
  );
}
