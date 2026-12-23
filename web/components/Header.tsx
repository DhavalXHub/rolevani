"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { signIn } from "@/lib/authClient";
import { useMe } from "@/lib/useMe";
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
  const { me } = useMe();
  const views = me?.signed_in && me.is_admin ? [...VIEWS, { href: "/admin", label: "Admin" }] : VIEWS;
  return (
    <header className={styles.header}>
      <div className={styles.inner}>
        <Link href="/" className={styles.name}>
          Rolevani
        </Link>
        <nav aria-label="Main" className={styles.nav}>
          {views.map(({ href, label }) => (
            <Link key={href} href={href} aria-current={path === href ? "page" : undefined}>
              {label}
            </Link>
          ))}
        </nav>
        {me?.signed_in === false && (
          <button type="button" className={styles.signIn} onClick={() => signIn(path)}>
            Sign in
          </button>
        )}
      </div>
    </header>
  );
}
