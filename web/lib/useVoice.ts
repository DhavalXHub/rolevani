"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";

export type VoiceState =
  "ready" | "starting" | "listening" | "processing" | "unclear" | "blocked" | "unavailable" | "failed";

type Recognition = EventTarget & {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  start(): void;
  stop(): void;
  abort(): void;
  onresult:
    | ((event: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void)
    | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
};

type SpeechWindow = Window & {
  SpeechRecognition?: new () => Recognition;
  webkitSpeechRecognition?: new () => Recognition;
};

const LONGEST_RECORDING_MS = 15_000;
/** People stop to think inside a sentence, so only a longer silence ends it. */
const SILENCE_MS = 2_500;
/** The first bar of the level meter. */
const SPEAKING_LEVEL = 0.12;
const LONGEST_LISTENING_MS = 30_000;

/** Speech to text: the browser's own recogniser where there is one, otherwise a short recording sent to Whisper. */
export function useVoice(onText: (text: string, isFinal: boolean) => void) {
  const [state, setState] = useState<VoiceState>("ready");
  const [level, setLevel] = useState(0);
  const [problem, setProblem] = useState("");
  // Counts attempts. An answer that belongs to an older one, or to a page that was left, is dropped.
  const attempt = useRef(0);
  const stopRef = useRef<(() => void) | null>(null);
  const cleanupRef = useRef<(() => void) | null>(null);
  const onTextRef = useRef(onText);
  onTextRef.current = onText;

  const cleanUp = useCallback(() => {
    attempt.current += 1;
    cleanupRef.current?.();
    cleanupRef.current = null;
    stopRef.current = null;
    setLevel(0);
  }, []);

  useEffect(() => cleanUp, [cleanUp]);

  const start = useCallback(async () => {
    cleanUp();
    const own = attempt.current;
    let stream: MediaStream;
    setState("starting");
    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        setState("unavailable");
        return;
      }
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (error) {
      if (own !== attempt.current) return;
      setState(error instanceof DOMException && error.name === "NotFoundError" ? "unavailable" : "blocked");
      return;
    }
    if (own !== attempt.current) {
      for (const track of stream.getTracks()) track.stop();
      return;
    }
    const Recognizer =
      (window as SpeechWindow).SpeechRecognition ?? (window as SpeechWindow).webkitSpeechRecognition;
    // On Android only one of them can hear the microphone, so the recogniser gets it and there is no meter.
    const isShared = !(Recognizer && /Android/i.test(navigator.userAgent));
    let lastLoud = 0;
    const measure = (loudness: number) => {
      setLevel(loudness);
      if (loudness > SPEAKING_LEVEL) lastLoud = Date.now();
    };
    const stopMeter = isShared ? watchLevel(stream, measure) : () => undefined;
    const release = () => {
      stopMeter();
      for (const track of stream.getTracks()) track.stop();
    };
    setState("listening");

    const record = () => {
      const recorder = new MediaRecorder(stream);
      const parts: Blob[] = [];
      const stopRecording = () => recorder.state === "recording" && recorder.stop();
      const timer = setTimeout(stopRecording, LONGEST_RECORDING_MS);
      const pause = setInterval(
        () => lastLoud > 0 && Date.now() - lastLoud > SILENCE_MS && stopRecording(),
        250,
      );
      recorder.ondataavailable = (event) => parts.push(event.data);
      recorder.onstop = async () => {
        clearTimeout(timer);
        clearInterval(pause);
        cleanUp();
        const waiting = attempt.current;
        setState("processing");
        try {
          const audio = new Blob(parts, { type: recorder.mimeType });
          const { text } = await api<{ text: string }>("/transcribe", {
            method: "POST",
            headers: { "Content-Type": recorder.mimeType.split(";")[0] ?? "audio/webm" },
            body: audio,
          });
          if (waiting !== attempt.current) return;
          setState(text ? "ready" : "unclear");
          if (text) onTextRef.current(text, true);
        } catch (error) {
          if (waiting !== attempt.current) return;
          setProblem((error as Error).message);
          setState("failed");
        }
      };
      stopRef.current = stopRecording;
      cleanupRef.current = () => {
        clearTimeout(timer);
        clearInterval(pause);
        recorder.onstop = null;
        if (recorder.state === "recording") recorder.stop();
        release();
      };
      recorder.start();
    };

    if (!Recognizer) {
      record();
      return;
    }
    if (!isShared) release();
    const listenAgain = async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        if (own === attempt.current) record();
        else release();
      } catch {
        if (own === attempt.current) setState("blocked");
      }
    };
    const recognition = new Recognizer();
    let earlier = "";
    let heard = "";
    let handedOver = false;
    let isDone = false;
    let silence: ReturnType<typeof setTimeout> | undefined;
    const finish = () => {
      isDone = true;
      recognition.stop();
    };
    const longest = setTimeout(finish, LONGEST_LISTENING_MS);
    // Android repeats words when it listens without a break, so there it is started again instead.
    recognition.continuous = isShared;
    recognition.lang = "en-IN";
    recognition.interimResults = true;
    recognition.onresult = ({ results }) => {
      const now = Array.from(results, (result) => result[0]?.transcript.trim() ?? "").join(" ");
      heard = `${earlier} ${now}`.trim();
      clearTimeout(silence);
      silence = setTimeout(finish, SILENCE_MS);
      onTextRef.current(heard, false);
    };
    recognition.onerror = ({ error }) => {
      if (error === "network" || error === "service-not-allowed" || error === "language-not-supported") {
        // Some browsers offer the recogniser but have no service behind it.
        handedOver = true;
        clearTimeout(longest);
        if (isShared) record();
        else void listenAgain();
      } else if (error === "not-allowed") {
        handedOver = true;
        cleanUp();
        setState("blocked");
      }
    };
    recognition.onend = () => {
      if (handedOver) return;
      if (!isDone && heard !== earlier) {
        // The browser stopped at a short pause. Keep listening until the silence is long enough.
        earlier = heard;
        recognition.start();
        return;
      }
      cleanUp();
      setState(heard ? "ready" : "unclear");
      if (heard) onTextRef.current(heard, true);
    };
    stopRef.current = finish;
    cleanupRef.current = () => {
      clearTimeout(silence);
      clearTimeout(longest);
      recognition.onend = null;
      recognition.abort();
      release();
    };
    recognition.start();
  }, [cleanUp]);

  const stop = useCallback(() => stopRef.current?.(), []);
  return { state, level, problem, start, stop };
}

/** Report the loudness of the microphone, from 0 to 1, about 15 times a second. */
function watchLevel(stream: MediaStream, report: (level: number) => void) {
  const context = new AudioContext();
  const analyser = context.createAnalyser();
  analyser.fftSize = 512;
  context.createMediaStreamSource(stream).connect(analyser);
  const samples = new Float32Array(analyser.fftSize);
  const timer = setInterval(() => {
    analyser.getFloatTimeDomainData(samples);
    const power = samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length;
    report(Math.min(1, Math.sqrt(power) * 6));
  }, 66);
  return () => {
    clearInterval(timer);
    void context.close();
  };
}
