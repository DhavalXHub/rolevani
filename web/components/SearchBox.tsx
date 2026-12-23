"use client";

import { Button } from "@astryxdesign/core/Button";
import { Mic, Square } from "lucide-react";
import { type FormEvent, useEffect, useRef } from "react";
import { useVoice, type VoiceState } from "@/lib/useVoice";
import styles from "./SearchBox.module.css";

const MESSAGES: Record<VoiceState, string> = {
  ready: "",
  starting: "Waiting for the microphone. Allow it if the browser asks.",
  listening: "Listening. Say what you want, then pause.",
  processing: "Turning your words into text.",
  unclear: "That was not clear. Try again closer to the microphone, or type it.",
  blocked: "The microphone is blocked. Allow it from the address bar, or type your search.",
  unavailable: "No microphone was found. Type your search.",
  failed: "",
};
const METER_BARS = [0.12, 0.28, 0.44, 0.6, 0.76];

type Props = {
  text: string;
  onText: (text: string) => void;
  onSearch: (text: string) => void;
};

export function SearchBox({ text, onText, onSearch }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const voice = useVoice((heard, isFinal) => {
    onText(heard);
    if (isFinal) onSearch(heard);
  });
  const isListening = voice.state === "listening";
  const message = voice.state === "failed" ? voice.problem : MESSAGES[voice.state];

  // Keep what was typed while the page was still loading.
  useEffect(() => {
    if (input.current?.value) onText(input.current.value);
  }, [onText]);

  function submit(event: FormEvent) {
    event.preventDefault();
    input.current?.blur();
    onSearch(text);
  }

  return (
    <search>
      <form action="/" onSubmit={submit}>
        <div className={styles.box} data-state={voice.state}>
          <label htmlFor="request" className="visually-hidden">
            What are you looking for?
          </label>
          <input
            ref={input}
            id="request"
            name="q"
            type="text"
            enterKeyHint="search"
            autoComplete="off"
            maxLength={300}
            placeholder="Paid AI internships near Ahmedabad"
            value={text}
            onChange={(event) => onText(event.target.value)}
          />
          {isListening && (
            <span className={styles.meter} aria-hidden="true">
              {METER_BARS.map((threshold) => (
                <i key={threshold} data-lit={voice.level >= threshold || undefined} />
              ))}
            </span>
          )}
          <button
            type="button"
            className={styles.microphone}
            aria-pressed={isListening}
            aria-label={isListening ? "Stop listening" : "Search by voice"}
            disabled={voice.state === "processing" || voice.state === "starting"}
            onClick={isListening ? voice.stop : voice.start}
          >
            {isListening ? <Square size={18} aria-hidden="true" /> : <Mic size={20} aria-hidden="true" />}
          </button>
          <Button label="Search" type="submit" variant="primary" size="lg" />
        </div>
        <p
          className={styles.message}
          role="status"
          data-problem={["unclear", "blocked", "unavailable", "failed"].includes(voice.state) || undefined}
        >
          {message}
        </p>
      </form>
    </search>
  );
}
