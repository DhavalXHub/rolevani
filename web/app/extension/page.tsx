import type { Metadata } from "next";
import styles from "@/components/Article.module.css";

export const metadata: Metadata = {
  title: "Browser extension",
  description: "Add the Rolevani extension to fill Greenhouse, Lever and Ashby application forms.",
};

export default function ExtensionPage() {
  return (
    <article className={styles.article}>
      <h1>Browser extension</h1>
      <p>
        The extension fills application forms on Greenhouse, Lever and Ashby with details you have confirmed.
        You check the form and press Submit yourself. It never submits anything.
      </p>
      <h2>Add it to Chrome, Edge or Brave</h2>
      <ol>
        <li>
          <a href="/rolevani-extension.zip" download>
            Download the extension
          </a>{" "}
          and unzip it into a folder you will keep.
        </li>
        <li>
          Open <code>chrome://extensions</code> and turn on Developer mode.
        </li>
        <li>Choose “Load unpacked” and pick the folder.</li>
        <li>Reload Rolevani. “Fill the form for me” now opens and fills the form.</li>
      </ol>
      <h2>What it can reach</h2>
      <p>
        Only Rolevani and the application pages of Greenhouse, Lever and Ashby. It leaves password fields,
        questions it does not recognise, and personal questions such as gender or disability empty, and marks
        them for you.
      </p>
    </article>
  );
}
