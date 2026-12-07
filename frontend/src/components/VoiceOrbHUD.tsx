import React, { useEffect, useRef, useState } from "react";
import { Mic, MicOff, Send, SlidersHorizontal, Volume2, VolumeX, Radio, Sparkles } from "lucide-react";
import { apiFetch, getAuthToken } from "../api/client";
import type { ChatMessage } from "../types";

interface VoiceOrbHUDProps {
  onOpenSettings?: () => void;
}

export const VoiceOrbHUD: React.FC<VoiceOrbHUDProps> = ({ onOpenSettings }) => {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [orbState, setOrbState] = useState<"idle" | "listening" | "thinking" | "speaking">("idle");
  const [statusLabel, setStatusLabel] = useState("ULTRON // ONLINE");
  const [speakReplies, setSpeakReplies] = useState(true);
  const [wakeWordEnabled, setWakeWordEnabled] = useState(false);
  const [wakeListening, setWakeListening] = useState(false);
  const [micPermission, setMicPermission] = useState<"unknown" | "granted" | "denied">("unknown");
  const [showVoicePanel, setShowVoicePanel] = useState(false);

  const [voiceCfg, setVoiceCfg] = useState({
    tts_voice_name: "Charon",
    tts_voice_id: "",
    tts_model: "gemini-3.8-flash-tts",
    stt_model: "gemini-3.5-transcribe",
    has_tts_key: "False",
    has_stt_key: "False",
  });
  const [prebuiltVoices, setPrebuiltVoices] = useState<{ name: string; tone: string }[]>([]);
  const [voiceStatusMsg, setVoiceStatusMsg] = useState("");

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const recognitionRef = useRef<any>(null);
  const audioPlayerRef = useRef<HTMLAudioElement | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    loadInitial();
    connectWebSocket();
    return () => {
      wsRef.current?.close();
      stopWakeListener();
    };
  }, []);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  async function loadInitial() {
    try {
      const [hist, vCfg, voices] = await Promise.all([
        apiFetch<{ messages: ChatMessage[] }>("/api/chat/history?session_id=default&limit=30"),
        apiFetch<any>("/api/voice/config"),
        apiFetch<{ prebuilt: { name: string; tone: string }[] }>("/api/voice/voices"),
      ]);
      setMessages(hist.messages || []);
      setVoiceCfg((prev) => ({ ...prev, ...vCfg }));
      setPrebuiltVoices(voices.prebuilt || []);
    } catch {
      // handled gracefully
    }
  }

  function connectWebSocket() {
    try {
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      const tok = getAuthToken();
      const qs = tok ? `?token=${encodeURIComponent(tok)}` : "";
      const ws = new WebSocket(`${proto}//${window.location.host}/ws/ultron${qs}`);
      ws.onopen = () => setStatusLabel("ULTRON // ONLINE");
      ws.onclose = () => setStatusLabel("ULTRON // RECONNECTING");
      ws.onmessage = (ev) => {
        try {
          const data = JSON.parse(ev.data);
          if (data.type === "chat_reply") {
            setMessages((prev) => [...prev, { role: "assistant", content: data.reply }]);
            if (data.audio_base64) {
              playBase64Audio(data.audio_base64, data.audio_mime_type || "audio/wav");
            } else if (speakReplies) {
              speakWithBrowserFallback(data.reply);
            } else {
              setOrbState("idle");
            }
          }
        } catch {
          // ignore
        }
      };
      wsRef.current = ws;
    } catch {
      // fallback to REST
    }
  }

  function playBase64Audio(b64: string, mimeType: string) {
    try {
      const byteChars = atob(b64);
      const bytes = new Uint8Array(byteChars.length);
      for (let i = 0; i < byteChars.length; i++) bytes[i] = byteChars.charCodeAt(i);
      const blob = new Blob([bytes], { type: mimeType });
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audioPlayerRef.current = audio;
      setOrbState("speaking");
      setStatusLabel("ULTRON // SPEAKING");
      audio.onended = () => {
        setOrbState("idle");
        setStatusLabel("ULTRON // ONLINE");
        URL.revokeObjectURL(url);
      };
      audio.onerror = () => {
        setOrbState("idle");
        setStatusLabel("ULTRON // ONLINE");
      };
      audio.play().catch(() => setOrbState("idle"));
    } catch {
      setOrbState("idle");
    }
  }

  function speakWithBrowserFallback(text: string) {
    if (!("speechSynthesis" in window)) {
      setOrbState("idle");
      return;
    }
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.rate = 1.02;
    setOrbState("speaking");
    setStatusLabel("ULTRON // SPEAKING (LOCAL)");
    utter.onend = () => {
      setOrbState("idle");
      setStatusLabel("ULTRON // ONLINE");
    };
    window.speechSynthesis.speak(utter);
  }

  async function playTextWithGeminiOrFallback(text: string) {
    if (voiceCfg.has_tts_key === "True") {
      try {
        setOrbState("speaking");
        setStatusLabel("ULTRON // SYNTHESIZING");
        const blob = await apiFetch<Blob>("/api/voice/tts", {
          method: "POST",
          body: JSON.stringify({ text }),
        });
        const url = URL.createObjectURL(blob);
        const audio = new Audio(url);
        audio.onended = () => {
          setOrbState("idle");
          setStatusLabel("ULTRON // ONLINE");
          URL.revokeObjectURL(url);
        };
        await audio.play();
        return;
      } catch {
        // fallback below
      }
    }
    speakWithBrowserFallback(text);
  }

  async function sendMessage(textToSend: string) {
    const clean = textToSend.trim();
    if (!clean) return;
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: clean }]);
    setOrbState("thinking");
    setStatusLabel("ULTRON // PROCESSING");

    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(
        JSON.stringify({
          message: clean,
          session_id: "default",
          speak: speakReplies && voiceCfg.has_tts_key === "True",
        })
      );
      return;
    }

    try {
      const res = await apiFetch<any>("/api/chat", {
        method: "POST",
        body: JSON.stringify({
          message: clean,
          session_id: "default",
          speak: speakReplies && voiceCfg.has_tts_key === "True",
        }),
      });
      setMessages((prev) => [...prev, { role: "assistant", content: res.reply }]);
      if (res.audio_base64) {
        playBase64Audio(res.audio_base64, res.audio_mime_type || "audio/wav");
      } else if (speakReplies) {
        speakWithBrowserFallback(res.reply);
      } else {
        setOrbState("idle");
        setStatusLabel("ULTRON // ONLINE");
      }
    } catch (err: any) {
      setMessages((prev) => [...prev, { role: "assistant", content: `Error: ${err.message}` }]);
      setOrbState("idle");
      setStatusLabel("ULTRON // ERROR");
    }
  }

  async function togglePushToTalk() {
    if (orbState === "listening") {
      mediaRecorderRef.current?.stop();
      setOrbState("thinking");
      setStatusLabel("ULTRON // TRANSCRIBING");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      setMicPermission("granted");
      audioChunksRef.current = [];
      const recorder = new MediaRecorder(stream);
      mediaRecorderRef.current = recorder;

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunksRef.current.push(e.data);
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(audioChunksRef.current, { type: recorder.mimeType || "audio/webm" });
        const form = new FormData();
        form.append("file", blob, "command.webm");
        try {
          const stt = await apiFetch<{ ok: boolean; transcript?: string; error?: string }>("/api/voice/stt", {
            method: "POST",
            body: form,
          });
          if (stt.ok && stt.transcript) {
            await sendMessage(stt.transcript);
          } else {
            setVoiceStatusMsg(stt.error || "Could not transcribe audio. Check GEMINI_STT_API_KEY in Settings.");
            setOrbState("idle");
            setStatusLabel("ULTRON // ONLINE");
          }
        } catch (err: any) {
          setVoiceStatusMsg(`STT Error: ${err.message}`);
          setOrbState("idle");
          setStatusLabel("ULTRON // ONLINE");
        }
      };

      recorder.start();
      setOrbState("listening");
      setStatusLabel("MIC // LISTENING (TAP TO SEND)");
    } catch {
      setMicPermission("denied");
      setVoiceStatusMsg("Microphone permission denied. Allow mic access in browser settings.");
    }
  }

  function startWakeListener() {
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      setVoiceStatusMsg("Browser Wake Word (Web Speech API) is not supported on this browser; use Push-to-Talk.");
      setWakeWordEnabled(false);
      return;
    }
    const rec = new SpeechRec();
    rec.continuous = true;
    rec.interimResults = false;
    rec.lang = "en-US";
    rec.onstart = () => setWakeListening(true);
    rec.onend = () => {
      setWakeListening(false);
      if (wakeWordEnabled) {
        try {
          rec.start();
        } catch {
          // ignore
        }
      }
    };
    rec.onresult = (event: any) => {
      const last = event.results[event.results.length - 1];
      const transcript = (last?.[0]?.transcript || "").trim();
      if (!transcript) return;
      if (/hey\s+ultron/i.test(transcript)) {
        const afterWake = transcript.replace(/.*hey\s+ultron[,\s]*/i, "").trim();
        if (!afterWake) {
          const wakeReply = "Haan boss, boliye?";
          setMessages((prev) => [...prev, { role: "user", content: "Hey Ultron" }, { role: "assistant", content: wakeReply }]);
          playTextWithGeminiOrFallback(wakeReply);
        } else {
          sendMessage(afterWake);
        }
      }
    };
    recognitionRef.current = rec;
    try {
      rec.start();
      setWakeWordEnabled(true);
    } catch {
      setWakeWordEnabled(false);
    }
  }

  function stopWakeListener() {
    setWakeWordEnabled(false);
    setWakeListening(false);
    try {
      recognitionRef.current?.stop();
    } catch {
      // ignore
    }
  }

  async function saveQuickVoiceConfig() {
    setVoiceStatusMsg("Saving & validating voice...");
    try {
      await apiFetch("/api/settings", {
        method: "PUT",
        body: JSON.stringify({
          settings: {
            GEMINI_TTS_VOICE_NAME: voiceCfg.tts_voice_name,
            GEMINI_TTS_VOICE_ID: voiceCfg.tts_voice_id,
            GEMINI_TTS_MODEL: voiceCfg.tts_model,
            GEMINI_STT_MODEL: voiceCfg.stt_model,
          },
        }),
      });
      const val = await apiFetch<any>("/api/voice/validate", { method: "POST" });
      if (val.valid) {
        setVoiceStatusMsg(`Validated (${val.mode}): ${val.voice}`);
      } else {
        setVoiceStatusMsg(val.error || "Saved, awaiting API key for live validation.");
      }
    } catch (err: any) {
      setVoiceStatusMsg(`Error: ${err.message}`);
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {/* Futuristic HUD Stage */}
      <div className="hud-stage" style={{ padding: "22px 18px 28px" }}>
        <div className="perspective-grid" />

        {/* Top HUD Status Bar */}
        <div
          className="mono"
          style={{
            position: "relative",
            zIndex: 2,
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: 10,
            marginBottom: 18,
            fontSize: 12,
            color: "#67e8f9",
          }}
        >
          <span>● {statusLabel}</span>
          <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
            <span className={`badge ${wakeListening ? "badge-ok" : "badge-dim"}`}>
              <Radio size={12} /> {wakeListening ? 'WAKE: "HEY ULTRON" ACTIVE' : "WAKE WORD OFF"}
            </span>
            <button
              className="btn"
              style={{ padding: "5px 10px", fontSize: 12 }}
              onClick={() => (wakeWordEnabled ? stopWakeListener() : startWakeListener())}
            >
              {wakeWordEnabled ? "Disable Wake Word" : 'Enable "Hey Ultron"'}
            </button>
            <button
              className="btn"
              style={{ padding: "5px 10px", fontSize: 12 }}
              onClick={() => setSpeakReplies((s) => !s)}
            >
              {speakReplies ? <Volume2 size={14} /> : <VolumeX size={14} />}
              {speakReplies ? "Voice ON" : "Muted"}
            </button>
            <button
              className="btn"
              style={{ padding: "5px 10px", fontSize: 12 }}
              onClick={() => setShowVoicePanel((p) => !p)}
            >
              <SlidersHorizontal size={14} /> Voice Config
            </button>
          </div>
        </div>

        {/* Center Glowing Orb */}
        <div style={{ position: "relative", zIndex: 2, textAlign: "center", padding: "8px 0 18px" }}>
          <div className={`ultron-orb-wrap ${orbState}`}>
            <div className="ultron-orb-ring" />
            <div className="ultron-orb-ring-inner" />
            <div className="ultron-orb-core" />
          </div>

          <div style={{ marginTop: 18, display: "flex", justifyContent: "center", gap: 12, flexWrap: "wrap" }}>
            <button
              className={`btn ${orbState === "listening" ? "btn-danger" : "btn-primary"}`}
              style={{
                padding: "14px 28px",
                borderRadius: 999,
                fontSize: 15,
                boxShadow: "0 0 28px rgba(6, 182, 212, 0.35)",
              }}
              onClick={togglePushToTalk}
            >
              {orbState === "listening" ? <MicOff size={20} /> : <Mic size={20} />}
              {orbState === "listening" ? "Stop & Send Voice" : "Push to Talk"}
            </button>
          </div>
          {micPermission === "denied" && (
            <div className="mono" style={{ color: "#fda4af", fontSize: 12, marginTop: 8 }}>
              Microphone blocked — browser permissions me allow karein.
            </div>
          )}
          {voiceStatusMsg && (
            <div className="mono" style={{ color: "#a5f3fc", fontSize: 12, marginTop: 8 }}>
              {voiceStatusMsg}
            </div>
          )}
        </div>

        {/* Voice Configuration Drawer */}
        {showVoicePanel && (
          <div
            className="glass-card"
            style={{ position: "relative", zIndex: 3, padding: 14, marginTop: 10 }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
              <strong style={{ fontSize: 13 }}>Gemini Voice Configuration (Non-Secret)</strong>
              {onOpenSettings && (
                <button className="btn" style={{ padding: "4px 10px", fontSize: 11 }} onClick={onOpenSettings}>
                  API Keys in Settings
                </button>
              )}
            </div>
            <div className="grid-4">
              <div>
                <label className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>VOICE NAME</label>
                <select
                  className="select"
                  value={voiceCfg.tts_voice_name}
                  onChange={(e) => setVoiceCfg({ ...voiceCfg, tts_voice_name: e.target.value })}
                >
                  {prebuiltVoices.map((v) => (
                    <option key={v.name} value={v.name}>
                      {v.name} ({v.tone})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>CUSTOM VOICE ID (OPTIONAL)</label>
                <input
                  className="input"
                  placeholder="voice_... (overrides name)"
                  value={voiceCfg.tts_voice_id}
                  onChange={(e) => setVoiceCfg({ ...voiceCfg, tts_voice_id: e.target.value })}
                />
              </div>
              <div>
                <label className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>TTS MODEL</label>
                <input
                  className="input"
                  value={voiceCfg.tts_model}
                  onChange={(e) => setVoiceCfg({ ...voiceCfg, tts_model: e.target.value })}
                />
              </div>
              <div>
                <label className="mono" style={{ fontSize: 11, color: "#94a3b8" }}>STT MODEL</label>
                <input
                  className="input"
                  value={voiceCfg.stt_model}
                  onChange={(e) => setVoiceCfg({ ...voiceCfg, stt_model: e.target.value })}
                />
              </div>
            </div>
            <div style={{ marginTop: 10, display: "flex", justifyContent: "flex-end" }}>
              <button className="btn btn-primary" onClick={saveQuickVoiceConfig}>
                <Sparkles size={14} /> Save & Validate Voice
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Transcript + Text Command Box */}
      <div className="glass-card" style={{ padding: 16 }}>
        <div
          ref={scrollRef}
          style={{
            maxHeight: 330,
            overflowY: "auto",
            display: "flex",
            flexDirection: "column",
            gap: 10,
            marginBottom: 14,
            paddingRight: 4,
          }}
        >
          {messages.length === 0 && (
            <div style={{ color: "#94a3b8", fontSize: 13, textAlign: "center", padding: "24px 10px" }}>
              Assalam-o-Alaikum Boss! Text likhein ya Push-to-Talk press karein. Try: &quot;Hey Ultron&quot;,
              &quot;Yaad rakhna WebRyva meeting kal 4 PM hai&quot;, ya &quot;Mere pending tasks batao&quot;.
            </div>
          )}
          {messages.map((m, idx) => (
            <div
              key={idx}
              style={{
                alignSelf: m.role === "user" ? "flex-end" : "flex-start",
                maxWidth: "85%",
                padding: "10px 14px",
                borderRadius: 12,
                background: m.role === "user" ? "rgba(37, 99, 235, 0.28)" : "rgba(15, 23, 42, 0.85)",
                border: `1px solid ${m.role === "user" ? "rgba(96, 165, 250, 0.4)" : "rgba(34, 211, 238, 0.25)"}`,
                whiteSpace: "pre-wrap",
                fontSize: 13.5,
                lineHeight: 1.5,
              }}
            >
              <div className="mono" style={{ fontSize: 10, color: "#67e8f9", marginBottom: 4 }}>
                {m.role === "user" ? "BOSS" : "ULTRON"}
              </div>
              {m.content}
            </div>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage(input);
          }}
          style={{ display: "flex", gap: 10 }}
        >
          <input
            className="input"
            placeholder="Command ULTRON in Hinglish, Urdu, Hindi, or English..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
          />
          <button type="submit" className="btn btn-primary" disabled={!input.trim()}>
            <Send size={15} /> Send
          </button>
        </form>
      </div>
    </div>
  );
};
