import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TechInsight",
  description: "技術記事のナレッジベース",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="ja">
      <body>{children}</body>
    </html>
  );
}
