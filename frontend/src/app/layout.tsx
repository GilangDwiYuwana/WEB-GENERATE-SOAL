import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Generator Soal Main Yuk!",
  description:
    "Alat bantu internal editor untuk membuat, memeriksa, dan mengekspor soal kuis tebak gambar Main Yuk!",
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
          href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="min-h-screen antialiased text-brand-ink bg-[#F4F7FB]">
        <a href="#konten-utama" className="skip-link">
          Lewati ke konten utama
        </a>
        {children}
      </body>
    </html>
  );
}
