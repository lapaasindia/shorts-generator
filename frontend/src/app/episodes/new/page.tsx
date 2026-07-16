"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { apiUrl } from "@/lib/api";
import {
    EditTemplate,
    QuickPreset,
    StyleCatalog,
    fallbackStyleCatalog,
} from "@/lib/styleCatalog";

interface EpisodeFormData {
    title: string;
    source_url: string;
    target_reel_count: number;
    description: string;
    preset_id: string;
    edit_template_id: string;
    aspect_ratio: string;
    quality_preset: string;
    min_clip_duration: number;
    max_clip_duration: number;
}

type StyleTab = "presets" | "templates";

export default function NewEpisodePage() {
    const router = useRouter();
    const [formData, setFormData] = useState<EpisodeFormData>({
        title: "",
        source_url: "",
        target_reel_count: 100,
        description: "",
        preset_id: fallbackStyleCatalog.defaults.quick_preset_id,
        edit_template_id: fallbackStyleCatalog.defaults.edit_template_id,
        aspect_ratio: "9:16",
        quality_preset: "high",
        min_clip_duration: 15,
        max_clip_duration: 90,
    });
    const [subtitleFile, setSubtitleFile] = useState<File | null>(null);
    const [videoFile, setVideoFile] = useState<File | null>(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [useWhisper, setUseWhisper] = useState(false);
    const [selectedLanguage, setSelectedLanguage] = useState("auto");
    const [languages, setLanguages] = useState<Record<string, string>>({});
    const [styleCatalog, setStyleCatalog] = useState<StyleCatalog>(fallbackStyleCatalog);
    const [activeStyleTab, setActiveStyleTab] = useState<StyleTab>("presets");

    useEffect(() => {
        fetchLanguages();
        fetchCreativeDefaults();
    }, []);

    const fetchLanguages = async () => {
        try {
            const res = await fetch(apiUrl("/api/v1/episodes/transcription/languages"));
            if (res.ok) setLanguages(await res.json());
        } catch {
            console.log("Backend not running");
        }
    };

    const applyPreset = (preset: QuickPreset) => {
        setFormData((current) => ({
            ...current,
            preset_id: preset.id,
            target_reel_count: preset.target_reel_count,
            aspect_ratio: preset.aspect_ratio,
            quality_preset: preset.quality_preset,
            min_clip_duration: preset.min_clip_duration,
            max_clip_duration: preset.max_clip_duration,
        }));
    };

    const applyTemplate = (template: EditTemplate) => {
        setFormData((current) => ({
            ...current,
            edit_template_id: template.id,
        }));
    };

    const fetchCreativeDefaults = async () => {
        try {
            const [catalogRes, creativeRes, videoRes] = await Promise.all([
                fetch(apiUrl("/api/v1/settings/style-catalog")),
                fetch(apiUrl("/api/v1/settings/creative")),
                fetch(apiUrl("/api/v1/settings/video")),
            ]);

            const nextCatalog: StyleCatalog = catalogRes.ok
                ? await catalogRes.json()
                : fallbackStyleCatalog;
            setStyleCatalog(nextCatalog);

            const creative = creativeRes.ok ? await creativeRes.json() : {};
            const video = videoRes.ok ? await videoRes.json() : {};

            const presetId = creative.active_quick_preset_id || nextCatalog.defaults.quick_preset_id;
            const templateId = creative.active_edit_template_id || nextCatalog.defaults.edit_template_id;
            const preset = nextCatalog.quick_presets.find((item) => item.id === presetId)
                || nextCatalog.quick_presets[0];

            setFormData((current) => ({
                ...current,
                preset_id: preset.id,
                edit_template_id: templateId,
                target_reel_count: video.default_target_reels || preset.target_reel_count,
                aspect_ratio: video.aspect_ratio || preset.aspect_ratio,
                quality_preset: video.quality_preset || preset.quality_preset,
                min_clip_duration: video.min_clip_duration || preset.min_clip_duration,
                max_clip_duration: video.max_clip_duration || preset.max_clip_duration,
            }));
        } catch {
            const fallbackPreset = fallbackStyleCatalog.quick_presets[0];
            setFormData((current) => ({
                ...current,
                preset_id: fallbackPreset.id,
                edit_template_id: fallbackStyleCatalog.defaults.edit_template_id,
                target_reel_count: fallbackPreset.target_reel_count,
                aspect_ratio: fallbackPreset.aspect_ratio,
                quality_preset: fallbackPreset.quality_preset,
                min_clip_duration: fallbackPreset.min_clip_duration,
                max_clip_duration: fallbackPreset.max_clip_duration,
            }));
        }
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setLoading(true);
        setError("");

        try {
            // Create episode
            const res = await fetch(apiUrl("/api/v1/episodes/"), {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(formData),
            });

            if (!res.ok) throw new Error("Failed to create episode");

            const episode = await res.json();

            // Upload subtitle if provided
            if (subtitleFile) {
                const formDataSub = new FormData();
                formDataSub.append("file", subtitleFile);
                await fetch(apiUrl(`/api/v1/episodes/${episode.id}/upload-subtitle`), {
                    method: "POST",
                    body: formDataSub,
                });
            }

            // Upload video if provided
            if (videoFile) {
                const formDataVid = new FormData();
                formDataVid.append("file", videoFile);
                await fetch(apiUrl(`/api/v1/episodes/${episode.id}/upload-video`), {
                    method: "POST",
                    body: formDataVid,
                });
            }

            // Start download if URL provided and no video uploaded
            if (formData.source_url && !videoFile) {
                await fetch(apiUrl(`/api/v1/episodes/${episode.id}/download`), {
                    method: "POST",
                });
            }

            // Start Whisper transcription if selected and no subtitle uploaded
            if (useWhisper && !subtitleFile && (videoFile || formData.source_url)) {
                // Wait a moment for video to be available, then trigger transcription
                setTimeout(async () => {
                    await fetch(apiUrl(`/api/v1/episodes/${episode.id}/transcribe?language=${selectedLanguage}`), {
                        method: "POST",
                    });
                }, 2000); // Small delay to ensure video is ready
            }

            router.push(`/episodes/${episode.id}`);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Something went wrong");
        } finally {
            setLoading(false);
        }
    };

    const selectedPreset = styleCatalog.quick_presets.find((preset) => preset.id === formData.preset_id)
        || styleCatalog.quick_presets[0];
    const selectedTemplate = styleCatalog.edit_templates.find((template) => template.id === formData.edit_template_id)
        || styleCatalog.edit_templates[0];

    return (
        <div className="max-w-4xl mx-auto animate-fade-in">
            {/* Header */}
            <div className="mb-10">
                <Link
                    href="/episodes"
                    className="text-[var(--text-secondary)] hover:text-white mb-4 inline-flex items-center gap-2"
                >
                    ← Back to Episodes
                </Link>
                <h1 className="text-3xl font-bold mt-4">Add New Episode</h1>
                <p className="text-[var(--text-secondary)] mt-1">
                    Upload a podcast video or provide a YouTube URL
                </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-8">
                {error && (
                    <div className="p-4 bg-red-500/20 border border-red-500/50 rounded-lg text-red-400">
                        {error}
                    </div>
                )}

                {/* Title */}
                <div className="card">
                    <label className="block mb-2 font-medium">Episode Title *</label>
                    <input
                        type="text"
                        className="input"
                        placeholder="Enter episode title..."
                        value={formData.title}
                        onChange={(e) => setFormData({ ...formData, title: e.target.value })}
                        required
                    />
                </div>

                {/* Creative Style */}
                <div className="style-picker">
                    <div className="style-tabs">
                        <button
                            type="button"
                            onClick={() => setActiveStyleTab("presets")}
                            className={`style-tab ${activeStyleTab === "presets" ? "active" : ""}`}
                        >
                            Quick presets
                        </button>
                        <button
                            type="button"
                            onClick={() => setActiveStyleTab("templates")}
                            className={`style-tab ${activeStyleTab === "templates" ? "active" : ""}`}
                        >
                            AI edit templates
                        </button>
                    </div>

                    <div className="style-selector-body">
                        {activeStyleTab === "presets" ? (
                            <div className="space-y-5">
                                <div className="style-section-header">
                                    <div>
                                        <h2>Caption</h2>
                                        <p>
                                            {selectedPreset?.subtitle}
                                        </p>
                                    </div>
                                    <span className="badge badge-primary">{selectedPreset?.name}</span>
                                </div>

                                <div className="style-strip">
                                    {styleCatalog.quick_presets.map((preset) => {
                                        const selected = formData.preset_id === preset.id;
                                        return (
                                            <button
                                                key={preset.id}
                                                type="button"
                                                onClick={() => applyPreset(preset)}
                                                className={`preset-tile ${selected ? "is-selected" : ""}`}
                                            >
                                                <div
                                                    className="preset-preview"
                                                    style={{ background: preset.background }}
                                                >
                                                    <div className="preset-preview-band">
                                                        {preset.preview_lines.map((line) => (
                                                            <div
                                                                key={line}
                                                                className="preset-preview-line"
                                                                style={{ color: line.length <= 5 ? preset.accent : "#F8FAFC" }}
                                                            >
                                                                {line}
                                                            </div>
                                                        ))}
                                                    </div>
                                                </div>
                                                <div className="preset-tile-meta">
                                                    <div className="preset-tile-name">{preset.name}</div>
                                                    <div className="preset-tile-detail">
                                                        {preset.target_reel_count} clips
                                                    </div>
                                                </div>
                                            </button>
                                        );
                                    })}
                                </div>
                            </div>
                        ) : (
                            <div className="space-y-5">
                                <div className="style-section-header">
                                    <div>
                                        <h2>Template</h2>
                                        <p>
                                            {selectedTemplate?.subtitle}
                                        </p>
                                    </div>
                                    <span className="badge badge-primary">{selectedTemplate?.name}</span>
                                </div>

                                <div className="style-strip">
                                    {styleCatalog.edit_templates.map((template) => {
                                        const selected = formData.edit_template_id === template.id;
                                        return (
                                            <button
                                                key={template.id}
                                                type="button"
                                                onClick={() => applyTemplate(template)}
                                                className={`phone-tile ${selected ? "is-selected" : ""}`}
                                            >
                                                <div className="phone-frame">
                                                    <div
                                                        className="phone-screen"
                                                        style={{ background: template.background }}
                                                    >
                                                        <div
                                                            className="phone-title"
                                                            style={{ color: template.accent }}
                                                        >
                                                            {template.preview_title}
                                                        </div>
                                                        <div className="phone-caption">
                                                            {template.preview_caption}
                                                        </div>
                                                    </div>
                                                </div>
                                                <div className="phone-tile-meta">
                                                    <div className="phone-tile-name">{template.name}</div>
                                                </div>
                                            </button>
                                        );
                                    })}
                                </div>
                            </div>
                        )}

                        <div className="style-metric-grid">
                            <div className="style-metric">
                                <div className="style-metric-label">Format</div>
                                <div className="style-metric-value">{formData.aspect_ratio}</div>
                            </div>
                            <div className="style-metric">
                                <div className="style-metric-label">Quality</div>
                                <div className="style-metric-value capitalize">{formData.quality_preset}</div>
                            </div>
                            <div className="style-metric">
                                <div className="style-metric-label">Duration</div>
                                <div className="style-metric-value">
                                    {formData.min_clip_duration}-{formData.max_clip_duration}s
                                </div>
                            </div>
                            <div className="style-metric">
                                <div className="style-metric-label">Mode</div>
                                <div className="style-metric-value">{selectedTemplate?.mood}</div>
                            </div>
                        </div>
                    </div>
                </div>

                {/* Source */}
                <div className="card">
                    <label className="block mb-2 font-medium">Video Source</label>
                    <p className="text-sm text-[var(--text-muted)] mb-4">
                        Provide a YouTube URL or upload a video file directly
                    </p>

                    <div className="space-y-4">
                        <div>
                            <label className="text-sm text-[var(--text-secondary)]">YouTube URL</label>
                            <input
                                type="url"
                                className="input mt-1"
                                placeholder="https://youtube.com/watch?v=..."
                                value={formData.source_url}
                                onChange={(e) => setFormData({ ...formData, source_url: e.target.value })}
                            />
                        </div>

                        <div className="text-center text-[var(--text-muted)]">— or —</div>

                        <div>
                            <label className="text-sm text-[var(--text-secondary)]">Upload Video</label>
                            <input
                                type="file"
                                accept="video/*"
                                className="input mt-1"
                                onChange={(e) => setVideoFile(e.target.files?.[0] || null)}
                            />
                        </div>
                    </div>
                </div>

                {/* Subtitle */}
                <div className="card">
                    <label className="block mb-2 font-medium">Subtitles / Transcript</label>
                    <p className="text-sm text-[var(--text-muted)] mb-4">
                        Provide subtitles for AI analysis, or auto-generate using OpenAI Whisper
                    </p>

                    {/* Toggle */}
                    <div className="flex gap-4 mb-4">
                        <button
                            type="button"
                            onClick={() => setUseWhisper(false)}
                            className={`btn flex-1 ${!useWhisper ? "btn-primary" : "btn-secondary"}`}
                        >
                            📄 Upload Subtitle File
                        </button>
                        <button
                            type="button"
                            onClick={() => setUseWhisper(true)}
                            className={`btn flex-1 ${useWhisper ? "btn-primary" : "btn-secondary"}`}
                        >
                            🎙️ Generate with Whisper
                        </button>
                    </div>

                    {useWhisper ? (
                        <div className="bg-emerald-500/10 border border-emerald-500/30 rounded-lg p-4">
                            <div className="flex items-start gap-3">
                                <span className="text-2xl">🎙️</span>
                                <div className="flex-1">
                                    <h4 className="font-medium text-emerald-300 mb-1">OpenAI Whisper Transcription</h4>
                                    <p className="text-sm text-[var(--text-muted)] mb-3">
                                        Automatically generate subtitles from video audio using AI. Works for any language.
                                    </p>
                                    <div>
                                        <label className="text-sm text-[var(--text-secondary)] block mb-1">Select Language</label>
                                        <select
                                            value={selectedLanguage}
                                            onChange={(e) => setSelectedLanguage(e.target.value)}
                                            className="bg-[var(--card-bg)] border border-white/10 rounded-lg px-3 py-2 w-full"
                                        >
                                            {Object.entries(languages).map(([code, name]) => (
                                                <option key={code} value={code}>{name}</option>
                                            ))}
                                        </select>
                                    </div>
                                </div>
                            </div>
                        </div>
                    ) : (
                        <div>
                            <label className="text-sm text-[var(--text-secondary)] block mb-1">Subtitle File (SRT/VTT)</label>
                            <input
                                type="file"
                                accept=".srt,.vtt"
                                className="input"
                                onChange={(e) => setSubtitleFile(e.target.files?.[0] || null)}
                            />
                        </div>
                    )}
                </div>

                {/* Reel Count */}
                <div className="card">
                    <label className="block mb-2 font-medium">Target Reel Count</label>
                    <p className="text-sm text-[var(--text-muted)] mb-4">
                        How many viral moments should the AI find?
                    </p>
                    <div className="grid grid-cols-4 gap-3">
                        {[50, 100, 150, 200].map((count) => (
                            <button
                                key={count}
                                type="button"
                                onClick={() => setFormData({ ...formData, target_reel_count: count })}
                                className={`btn ${formData.target_reel_count === count ? "btn-primary" : "btn-secondary"}`}
                            >
                                {count}
                            </button>
                        ))}
                    </div>
                    <input
                        type="number"
                        className="input mt-4"
                        placeholder="Custom count..."
                        value={formData.target_reel_count}
                        onChange={(e) => setFormData({ ...formData, target_reel_count: parseInt(e.target.value) || 100 })}
                        min={10}
                        max={500}
                    />

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-5 pt-5 border-t border-white/5">
                        <div>
                            <label className="text-sm text-[var(--text-secondary)] block mb-1">Aspect Ratio</label>
                            <select
                                className="input"
                                value={formData.aspect_ratio}
                                onChange={(e) => setFormData({ ...formData, aspect_ratio: e.target.value })}
                            >
                                <option value="9:16">9:16 Vertical</option>
                                <option value="1:1">1:1 Square</option>
                                <option value="16:9">16:9 Landscape</option>
                            </select>
                        </div>
                        <div>
                            <label className="text-sm text-[var(--text-secondary)] block mb-1">Quality Preset</label>
                            <select
                                className="input"
                                value={formData.quality_preset}
                                onChange={(e) => setFormData({ ...formData, quality_preset: e.target.value })}
                            >
                                <option value="low">Low</option>
                                <option value="medium">Medium</option>
                                <option value="high">High</option>
                            </select>
                        </div>
                        <div>
                            <label className="text-sm text-[var(--text-secondary)] block mb-1">Min Duration</label>
                            <input
                                type="number"
                                className="input"
                                value={formData.min_clip_duration}
                                onChange={(e) => setFormData({ ...formData, min_clip_duration: parseInt(e.target.value) || 15 })}
                                min={5}
                                max={90}
                            />
                        </div>
                        <div>
                            <label className="text-sm text-[var(--text-secondary)] block mb-1">Max Duration</label>
                            <input
                                type="number"
                                className="input"
                                value={formData.max_clip_duration}
                                onChange={(e) => setFormData({ ...formData, max_clip_duration: parseInt(e.target.value) || 90 })}
                                min={15}
                                max={180}
                            />
                        </div>
                    </div>
                </div>

                {/* Description */}
                <div className="card">
                    <label className="block mb-2 font-medium">Description (Optional)</label>
                    <textarea
                        className="input"
                        rows={3}
                        placeholder="Add notes about this episode..."
                        value={formData.description}
                        onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                    />
                </div>

                {/* Submit */}
                <div className="flex gap-4">
                    <button
                        type="submit"
                        className="btn btn-primary btn-lg flex-1"
                        disabled={loading || !formData.title || (!subtitleFile && !useWhisper)}
                    >
                        {loading ? (
                            <>
                                <div className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
                                Creating...
                            </>
                        ) : (
                            <>Create Episode</>
                        )}
                    </button>
                    <Link href="/episodes" className="btn btn-secondary btn-lg">
                        Cancel
                    </Link>
                </div>
            </form>
        </div>
    );
}
