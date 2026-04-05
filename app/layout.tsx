import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Монгол Орчуулагч — Format Хадгалсан Орчуулга",
  description: "Ном, баримт бичгийг format, зураг, хүснэгт бүгдийг хадгалж монгол хэл рүү орчуулна",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="mn">
      <body>{children}</body>
    </html>
  );
}
