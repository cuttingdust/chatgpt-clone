"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  getSpeechRecognitionConstructor,
  isSpeechRecognitionSupported,
  mergeTranscriptFromEvent,
  speechErrorMessage,
  type SpeechRecognitionLike,
} from "@/lib/speech-input";

export interface UseSpeechInputOptions {
  lang?: string;
  onStart?: () => void;
  onInterim?: (text: string) => void;
  onFinal?: (text: string) => void;
  onError?: (message: string) => void;
}

function setListeningState(
  listeningRef: React.MutableRefObject<boolean>,
  setListening: React.Dispatch<React.SetStateAction<boolean>>,
  value: boolean,
) {
  listeningRef.current = value;
  setListening(value);
}

export function useSpeechInput(options: UseSpeechInputOptions = {}) {
  const { lang = "zh-CN" } = options;
  const [supported, setSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const listeningRef = useRef(false);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const callbacksRef = useRef(options);

  useEffect(() => {
    callbacksRef.current = options;
  }, [options]);

  useEffect(() => {
    setSupported(isSpeechRecognitionSupported());
    return () => {
      recognitionRef.current?.abort();
      recognitionRef.current = null;
      listeningRef.current = false;
    };
  }, []);

  const stopListening = useCallback(() => {
    setListeningState(listeningRef, setListening, false);
    const rec = recognitionRef.current;
    if (!rec) return;
    try {
      rec.stop();
    } catch {
      try {
        rec.abort();
      } catch {
        /* ignore */
      }
    }
  }, []);

  const startListening = useCallback(() => {
    if (listeningRef.current) {
      stopListening();
      return;
    }

    const SR = getSpeechRecognitionConstructor();
    if (!SR) {
      callbacksRef.current.onError?.("当前浏览器不支持语音输入（请使用 Chrome / Edge）。");
      return;
    }

    const recognition = new SR();
    recognition.lang = lang;
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.onresult = (event) => {
      const { interim, final } = mergeTranscriptFromEvent(event);
      if (interim) callbacksRef.current.onInterim?.(interim);
      if (final) callbacksRef.current.onFinal?.(final);
    };
    recognition.onerror = (event) => {
      if (event.error !== "aborted") {
        callbacksRef.current.onError?.(speechErrorMessage(event.error));
      }
      setListeningState(listeningRef, setListening, false);
    };
    recognition.onend = () => {
      setListeningState(listeningRef, setListening, false);
      recognitionRef.current = null;
    };

    recognitionRef.current = recognition;
    callbacksRef.current.onStart?.();
    setListeningState(listeningRef, setListening, true);
    try {
      recognition.start();
    } catch {
      setListeningState(listeningRef, setListening, false);
      recognitionRef.current = null;
      callbacksRef.current.onError?.("无法启动语音识别，请稍后重试。");
    }
  }, [lang, stopListening]);

  const toggleListening = useCallback(() => {
    if (listeningRef.current) stopListening();
    else startListening();
  }, [startListening, stopListening]);

  return { supported, listening, startListening, stopListening, toggleListening };
}
