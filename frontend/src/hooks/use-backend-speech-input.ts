"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { transcribeSpeech } from "@/lib/speech-transcribe";
import { isMediaRecorderSupported } from "@/lib/speech-backend";

export interface UseBackendSpeechInputOptions {
  token?: string | null;
  lang?: string;
  onStart?: () => void;
  onFinal?: (text: string) => void;
  onError?: (message: string) => void;
}

function pickMimeType(): string {
  if (typeof MediaRecorder === "undefined") return "audio/webm";
  if (MediaRecorder.isTypeSupported("audio/webm;codecs=opus")) return "audio/webm;codecs=opus";
  if (MediaRecorder.isTypeSupported("audio/webm")) return "audio/webm";
  if (MediaRecorder.isTypeSupported("audio/mp4")) return "audio/mp4";
  return "audio/webm";
}

function extensionForMime(mime: string): string {
  if (mime.includes("mp4")) return "m4a";
  if (mime.includes("ogg")) return "ogg";
  return "webm";
}

export function useBackendSpeechInput(options: UseBackendSpeechInputOptions = {}) {
  const { token, lang = "zh" } = options;
  const [supported, setSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const [processing, setProcessing] = useState(false);
  const listeningRef = useRef(false);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const mimeRef = useRef("audio/webm");
  const callbacksRef = useRef(options);

  useEffect(() => {
    callbacksRef.current = options;
  }, [options]);

  useEffect(() => {
    setSupported(isMediaRecorderSupported());
    return () => {
      recorderRef.current?.stop();
      streamRef.current?.getTracks().forEach((track) => track.stop());
    };
  }, []);

  const cleanupStream = useCallback(() => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    recorderRef.current = null;
  }, []);

  const transcribeRecording = useCallback(
    async (blob: Blob, mime: string) => {
      if (!token) {
        callbacksRef.current.onError?.("请先登录后再使用语音输入。");
        return;
      }
      setProcessing(true);
      try {
        const result = await transcribeSpeech({
          token,
          blob,
          language: lang,
          filename: `speech.${extensionForMime(mime)}`,
        });
        if (result.text) callbacksRef.current.onFinal?.(result.text);
      } catch (err) {
        callbacksRef.current.onError?.((err as Error).message || "语音识别失败");
      } finally {
        setProcessing(false);
      }
    },
    [lang, token],
  );

  const stopListening = useCallback(() => {
    if (!listeningRef.current) return;
    listeningRef.current = false;
    setListening(false);
    const recorder = recorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      recorder.stop();
      return;
    }
    cleanupStream();
  }, [cleanupStream]);

  const startListening = useCallback(async () => {
    if (listeningRef.current || processing) return;
    if (!supported) {
      callbacksRef.current.onError?.("当前浏览器不支持录音。");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mime = pickMimeType();
      mimeRef.current = mime;
      chunksRef.current = [];

      const recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };
      recorder.onstop = () => {
        cleanupStream();
        const blob = new Blob(chunksRef.current, { type: mimeRef.current });
        chunksRef.current = [];
        void transcribeRecording(blob, mimeRef.current);
      };
      recorder.onerror = () => {
        listeningRef.current = false;
        setListening(false);
        cleanupStream();
        callbacksRef.current.onError?.("录音失败，请重试。");
      };

      streamRef.current = stream;
      recorderRef.current = recorder;
      callbacksRef.current.onStart?.();
      listeningRef.current = true;
      setListening(true);
      recorder.start();
    } catch {
      cleanupStream();
      callbacksRef.current.onError?.("麦克风权限被拒绝，请在浏览器设置中允许访问。");
    }
  }, [cleanupStream, processing, supported, transcribeRecording]);

  const toggleListening = useCallback(() => {
    if (processing) return;
    if (listeningRef.current) stopListening();
    else void startListening();
  }, [processing, startListening, stopListening]);

  return { supported, listening, processing, startListening, stopListening, toggleListening };
}
