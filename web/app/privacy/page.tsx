import type { Metadata } from "next";
import styles from "@/components/Article.module.css";

export const metadata: Metadata = {
  title: "Privacy",
  description: "What Rolevani stores, which outside services it uses, and how to delete your data.",
};

export default function PrivacyPage() {
  return (
    <article className={styles.article}>
      <h1>Privacy</h1>
      <p>Rolevani is a student project. It has no advertising and no tracking, and it sells nothing.</p>

      <h2>If you only search</h2>
      <p>
        You need no account. Your search is used to find listings and is not stored with your identity. To
        stop abuse we count requests against a scrambled form of your network address, and delete those counts
        within two days. Your location is used only when you press “Use my location”, rounded to about a
        kilometre, and never stored.
      </p>

      <h2>If you sign in</h2>
      <ul>
        <li>We store your name and email address from Google.</li>
        <li>We store what you add: your profile, resume, saved openings, notes and applications.</li>
        <li>Your resume is stored only after you agree, and only you can open it.</li>
        <li>
          If you connect Gmail, we store an encrypted permission that can send mail and do nothing else. We
          cannot read your mail. Each application is sent only after you approve that exact message.
        </li>
      </ul>

      <h2>Outside services</h2>
      <ul>
        <li>
          <strong>Vercel</strong> runs the site, and <strong>Neon</strong> stores the database in Singapore.
        </li>
        <li>
          <strong>Google</strong> handles sign-in and, if you connect it, sends your applications through
          Gmail.
        </li>
        <li>
          <strong>Google Gemini</strong>, or <strong>Groq</strong> as a backup, drafts notes when you ask for
          one. They receive the listing and your confirmed skills, education, work, projects, city and
          availability, but not your name, email, phone or links. On the free plan Google may use this text to
          improve its products.
        </li>
        <li>
          When our own rules cannot read all of a search, its text goes to <strong>Groq</strong>, or{" "}
          <strong>Google Gemini</strong> as a backup. Your name, profile and account are not sent with it.
        </li>
        <li>
          <strong>Your browser’s speech service</strong> turns voice into text, which in Chrome is run by
          Google. If your browser has none, a short recording goes to <strong>Groq</strong>. We never store
          recordings.
        </li>
      </ul>

      <h2>Deleting and exporting</h2>
      <p>
        You can download everything or delete your account from your profile page. Deletion removes your data
        from the database at once; database backups expire within a day. Accounts unused for 12 months are
        deleted.
      </p>

      <h2>Questions</h2>
      <p>
        Open an issue on <a href="https://github.com/DhavalXHub/rolevani/issues">GitHub</a>, without personal
        details.
      </p>
    </article>
  );
}
