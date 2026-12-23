"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import styles from "./Header.module.css";

const VIEWS = [
  { href: "/", label: "Search" },
  { href: "/interested", label: "Interested" },
  { href: "/apply", label: "Apply" },
  { href: "/tracker", label: "Tracker" },
  { href: "/profile", label: "Profile" },
];

export function Header() {
  const path = usePathname();
  return (
    <header className={styles.header}>
      <div className={styles.inner}>
        <Link href="/" className={styles.name}>
          Rolevani
        </Link>
        <nav aria-label="Main" className={styles.nav}>
          {VIEWS.map(({ href, label }) => (
            <Link key={href} href={href} aria-current={path === href ? "page" : undefined}>
              {label}
            </Link>
          ))}
        </nav>
      </div>
    </header>
  );
}
