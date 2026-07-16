import type { Metadata } from "next";
import "./globals.css";
import Sidebar from "@/components/Sidebar";

export const metadata: Metadata = {
  title: "ReelMaker - AI Viral Clip Generator",
  description: "AI-Powered Viral Reel & Short Maker for Hindi Podcasts",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        <div className="flex min-h-screen">
          <Sidebar />
          <main className="flex-1 p-12 pt-10 overflow-auto">
            {children}
          </main>
        </div>
      </body>
    </html>
  );
}
