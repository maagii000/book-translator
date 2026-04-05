"use client";
import { useState, useRef, useCallback } from "react";
import styles from "./page.module.css";

type JobStatus = "idle" | "uploading" | "parsing" | "translating" | "rebuilding" | "done" | "error";

interface StatusData {
  status: string;
  progress: number;
  message: string;
}

const STATUS_LABELS: Record<string, string> = {
  idle: "",
  uploading: "Файл илгээж байна...",
  parsing: "Бүтцийг шинжилж байна...",
  translating: "Орчуулж байна...",
  rebuilding: "Файл сэргээж байна...",
  done: "Орчуулга дууслаа",
  error: "Алдаа гарлаа",
};

export default function Home() {
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [jobStatus, setJobStatus] = useState<JobStatus>("idle");
  const [progress, setProgress] = useState(0);
  const [message, setMessage] = useState("");
  const [eta, setEta] = useState("");
  const [showPreview, setShowPreview] = useState(false);
  const [downloadUrl, setDownloadUrl] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [outputName, setOutputName] = useState<string>("");
  const [error, setError] = useState<string>("");
  const fileInputRef = useRef<HTMLInputElement>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const startTimeRef = useRef<number | null>(null);

  const handleFile = (f: File) => {
    const ext = f.name.split(".").pop()?.toLowerCase();
    if (!["docx", "pdf"].includes(ext || "")) {
      setError("Зөвхөн .docx болон .pdf файл дэмжинэ.");
      return;
    }
    setError("");
    setFile(f);
    setJobStatus("idle");
    setDownloadUrl(null);
    setPreviewUrl(null);
    setProgress(0);
    setMessage("");
    setEta("");
  };

  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const f = e.dataTransfer.files[0];
    if (f) handleFile(f);
  }, []);

  const startTranslation = async () => {
    if (!file) return;
    setJobStatus("uploading");
    setProgress(5);
    setMessage("Файл илгээж байна...");
    setError("");
    setDownloadUrl(null);
    setPreviewUrl(null);
    setEta("");
    startTimeRef.current = Date.now();

    const formData = new FormData();
    formData.append("file", file);

    try {
      const apiBase = process.env.NEXT_PUBLIC_PYTHON_API || "http://localhost:8000";
      const res = await fetch(`${apiBase}/translate`, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "Серверт алдаа гарлаа" }));
        throw new Error(err.detail || "Серверт алдаа гарлаа");
      }

      const { job_id } = await res.json();
      pollStatus(job_id, apiBase);
    } catch (e: any) {
      setJobStatus("error");
      setError(e.message);
    }
  };

  const pollStatus = (jobId: string, apiBase: string) => {
    pollRef.current = setInterval(async () => {
      try {
        const res = await fetch(`${apiBase}/status/${jobId}`);
        const data: StatusData = await res.json();

        setProgress(data.progress);
        setMessage(data.message);
        setJobStatus(data.status as JobStatus);

        if (data.progress > 0 && data.progress < 100 && startTimeRef.current) {
          const elapsed = (Date.now() - startTimeRef.current) / 1000;
          const estimatedTotal = (elapsed / data.progress) * 100;
          const remaining = Math.max(0, estimatedTotal - elapsed);

          if (remaining > 60) {
            setEta(`Үлдсэн хугацаа: ~${Math.ceil(remaining / 60)} мин`);
          } else if (remaining > 0) {
            setEta(`Үлдсэн хугацаа: ~${Math.ceil(remaining)} сек`);
          } else {
            setEta("");
          }
        }

        if (data.status === "done") {
          clearInterval(pollRef.current!);
          setEta("");
          const ext = file?.name.split(".").pop()?.toLowerCase();
          const name = file?.name.replace(/\.[^/.]+$/, "") + "_MN." + ext;
          setOutputName(name);
          setDownloadUrl(`${apiBase}/download/${jobId}`);
          setPreviewUrl(`${apiBase}/download_preview/${jobId}`);
        } else if (data.status === "error") {
          clearInterval(pollRef.current!);
          setError(data.message);
        }
      } catch {
        clearInterval(pollRef.current!);
        setError("Серверт холбогдож чадсангүй.");
        setJobStatus("error");
      }
    }, 1200);
  };

  const reset = () => {
    setFile(null);
    setJobStatus("idle");
    setProgress(0);
    setMessage("");
    setDownloadUrl(null);
    setPreviewUrl(null);
    setError("");
    setEta("");
    setShowPreview(false);
    startTimeRef.current = null;
    if (pollRef.current) clearInterval(pollRef.current);
  };

  const isProcessing = ["uploading", "parsing", "translating", "rebuilding"].includes(jobStatus);

  return (
    <main className={styles.main}>
      <div className={styles.container}>
        <header className={styles.header}>
          <div className={styles.logo}>᠊</div>
          <h1 className={styles.title}>Монгол Орчуулагч</h1>
          <p className={styles.subtitle}>
            Номын файл upload хийхэд font, format, зураг, хүснэгт бүгдийг хадгалж монгол хэл рүү орчуулна
          </p>
        </header>

        {/* Upload zone */}
        {!file && (
          <div
            className={`${styles.dropzone} ${dragging ? styles.dragActive : ""}`}
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={onDrop}
            onClick={() => fileInputRef.current?.click()}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".docx,.pdf"
              style={{ display: "none" }}
              onChange={(e) => e.target.files?.[0] && handleFile(e.target.files[0])}
            />
            <div className={styles.dropIcon}>
              <svg width="40" height="40" viewBox="0 0 40 40" fill="none">
                <rect x="6" y="4" width="22" height="28" rx="3" stroke="currentColor" strokeWidth="1.5" fill="none" opacity="0.4" />
                <rect x="12" y="10" width="22" height="28" rx="3" stroke="currentColor" strokeWidth="1.5" fill="none" />
                <line x1="17" y1="18" x2="27" y2="18" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
                <line x1="17" y1="22" x2="27" y2="22" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
                <line x1="17" y1="26" x2="23" y2="26" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
              </svg>
            </div>
            <p className={styles.dropTitle}>Файл чирж оруулах эсвэл дарж сонгох</p>
            <p className={styles.dropSub}>.docx · .pdf — Ном, гарын авлага, техник баримт</p>
          </div>
        )}

        {error && (
          <div className={styles.errorBox}>{error}</div>
        )}

        {/* File selected state */}
        {file && !isProcessing && jobStatus !== "done" && (
          <div className={styles.fileCard}>
            <div className={styles.fileIcon}>
              {file.name.endsWith(".pdf") ? "PDF" : "DOC"}
            </div>
            <div className={styles.fileInfo}>
              <div className={styles.fileName}>{file.name}</div>
              <div className={styles.fileSize}>{(file.size / 1024).toFixed(0)} KB</div>
            </div>
            <button className={styles.removeBtn} onClick={reset}>✕</button>
          </div>
        )}

        {file && !isProcessing && jobStatus !== "done" && (
          <div className={styles.optionsRow}>
            <div className={styles.langBadge}>
              <span className={styles.langFrom}>Ямар ч хэл</span>
              <span className={styles.arrow}>→</span>
              <span className={styles.langTo}>Монгол</span>
            </div>
            <button className={styles.translateBtn} onClick={startTranslation}>
              Орчуулах
            </button>
          </div>
        )}

        {/* Progress state */}
        {isProcessing && (
          <div className={styles.progressCard}>
            <div className={styles.progressHeader}>
              <span className={styles.progressLabel}>
                {message || STATUS_LABELS[jobStatus]}
                {eta && <span style={{ opacity: 0.6, fontSize: "0.85em", marginLeft: "10px" }}>{eta}</span>}
              </span>
              <span className={styles.progressPct}>{progress}%</span>
            </div>
            <div className={styles.progressBar}>
              <div className={styles.progressFill} style={{ width: `${progress}%` }} />
            </div>
            <div className={styles.stages}>
              {["parsing", "translating", "rebuilding"].map((stage, i) => {
                const order = ["parsing", "translating", "rebuilding"];
                const currentIdx = order.indexOf(jobStatus);
                const stageIdx = order.indexOf(stage);
                const done = stageIdx < currentIdx;
                const active = stageIdx === currentIdx;
                return (
                  <div key={stage} className={`${styles.stage} ${done ? styles.stageDone : ""} ${active ? styles.stageActive : ""}`}>
                    <div className={styles.stageDot} />
                    <span>{["Шинжилгээ", "Орчуулга", "Сэргээлт"][i]}</span>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Done state */}
        {jobStatus === "done" && downloadUrl && !showPreview && (
          <div className={styles.doneCard}>
            <div className={styles.doneCheck}>✓</div>
            <div className={styles.doneText}>
              <div className={styles.doneName}>{outputName}</div>
              <div className={styles.doneSub}>Орчуулга амжилттай дууслаа</div>
            </div>
            <div className={styles.doneActions}>
              <a
                href={downloadUrl}
                download={outputName}
                className={styles.downloadBtn}
              >
                Татах
              </a>
              {file?.name.toLowerCase().endsWith(".pdf") && (
                <button className={styles.translateBtn} style={{ padding: "8px 18px", fontSize: "0.8rem", fontFamily: "inherit" }} onClick={() => setShowPreview(true)}>
                  Зэрэгцэж харах
                </button>
              )}
              <button className={styles.newBtn} onClick={reset}>Шинэ файл</button>
            </div>
          </div>
        )}

        {/* Side-by-Side Preview (PDF only) */}
        {showPreview && file && (
          <div className={styles.previewContainer}>
            <div className={styles.previewHeader}>
              <button className={styles.newBtn} onClick={() => setShowPreview(false)}>← Буцах</button>
              <span style={{ color: "#c8a96e", marginLeft: "20px", fontWeight: "bold" }}>Зэрэгцүүлэн харах горим (PDF)</span>
            </div>
            <div className={styles.previewGrid}>
              <div className={styles.previewCol}>
                <div className={styles.previewTitle}>Эх хувилбар ({file.name})</div>
                <iframe src={URL.createObjectURL(file)} className={styles.previewFrame} />
              </div>
              <div className={styles.previewCol}>
                <div className={styles.previewTitle}>Орчуулга ({outputName})</div>
                <iframe src={previewUrl ?? downloadUrl ?? undefined} className={styles.previewFrame} />
              </div>
            </div>
          </div>
        )}

        {/* Features */}
        {jobStatus === "idle" && !file && (
          <div className={styles.features}>
            {[
              { icon: "A", label: "Font хадгална", desc: "Фонт нэр, хэмжээ, bold, italic, өнгө бүгд" },
              { icon: "⊞", label: "Хүснэгт орчуулна", desc: "Нүдний merge, alignment, хүрээ хадгалагдана" },
              { icon: "◻", label: "Зураг хадгална", desc: "Зураг, диаграмм яг байрандаа, чанар алдагдахгүй" },
              { icon: "¶", label: "Бүтэц хадгална", desc: "Гарчиг, догол мөр, зай, хуудасны layout" },
            ].map((f, i) => (
              <div key={i} className={styles.feature}>
                <div className={styles.featureIcon}>{f.icon}</div>
                <div className={styles.featureLabel}>{f.label}</div>
                <div className={styles.featureDesc}>{f.desc}</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </main>
  );
}
