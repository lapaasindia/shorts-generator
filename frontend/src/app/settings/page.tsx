"use client";

import { useState, useEffect } from "react";
import { apiUrl } from "@/lib/api";
import {
    QuickPreset,
    StyleCatalog,
    fallbackStyleCatalog,
} from "@/lib/styleCatalog";

interface AISettings {
    active: string;
    google_cli: { enabled: boolean; model: string; command: string };
    codex_cli: { enabled: boolean; model: string; command: string };
    openai_api: { enabled: boolean; api_key: string; model: string };
    manual: { enabled: boolean };
}

interface VideoSettings {
    default_target_reels: number;
    min_clip_duration: number;
    max_clip_duration: number;
    aspect_ratio: string;
    quality_preset: string;
}

interface CreativeSettings {
    active_quick_preset_id: string;
    active_edit_template_id: string;
}

export default function SettingsPage() {
    const [aiSettings, setAISettings] = useState<AISettings>({
        active: "manual",
        google_cli: { enabled: false, model: "gemini-1.5-pro", command: "gemini" },
        codex_cli: { enabled: false, model: "gpt-4o", command: "codex" },
        openai_api: { enabled: false, api_key: "", model: "gpt-4o" },
        manual: { enabled: true },
    });
    const [videoSettings, setVideoSettings] = useState<VideoSettings>({
        default_target_reels: 100,
        min_clip_duration: 15,
        max_clip_duration: 90,
        aspect_ratio: "9:16",
        quality_preset: "high",
    });
    const [creativeSettings, setCreativeSettings] = useState<CreativeSettings>({
        active_quick_preset_id: fallbackStyleCatalog.defaults.quick_preset_id,
        active_edit_template_id: fallbackStyleCatalog.defaults.edit_template_id,
    });
    const [styleCatalog, setStyleCatalog] = useState<StyleCatalog>(fallbackStyleCatalog);
    const [promptTemplate, setPromptTemplate] = useState("");
    const [testResults, setTestResults] = useState<Record<string, { status: string; message: string }>>({});
    const [saving, setSaving] = useState(false);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        fetchSettings();
    }, []);

    const fetchSettings = async () => {
        try {
            const [aiRes, vidRes, promptRes, creativeRes, catalogRes] = await Promise.all([
                fetch(apiUrl("/api/v1/settings/ai-provider")),
                fetch(apiUrl("/api/v1/settings/video")),
                fetch(apiUrl("/api/v1/settings/prompt-template")),
                fetch(apiUrl("/api/v1/settings/creative")),
                fetch(apiUrl("/api/v1/settings/style-catalog")),
            ]);

            if (aiRes.ok) setAISettings(await aiRes.json());
            if (vidRes.ok) setVideoSettings(await vidRes.json());
            if (creativeRes.ok) setCreativeSettings(await creativeRes.json());
            if (catalogRes.ok) setStyleCatalog(await catalogRes.json());
            if (promptRes.ok) {
                const data = await promptRes.json();
                setPromptTemplate(data.template);
            }
        } catch {
            console.log("Backend not running");
        } finally {
            setLoading(false);
        }
    };

    const saveSettings = async () => {
        setSaving(true);
        try {
            await Promise.all([
                fetch(apiUrl("/api/v1/settings/ai-provider"), {
                    method: "PUT",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(aiSettings),
                }),
                fetch(apiUrl("/api/v1/settings/video"), {
                    method: "PUT",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(videoSettings),
                }),
                fetch(apiUrl("/api/v1/settings/creative"), {
                    method: "PUT",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(creativeSettings),
                }),
            ]);
            alert("Settings saved!");
        } catch {
            alert("Failed to save settings");
        } finally {
            setSaving(false);
        }
    };

    const applyQuickPreset = (preset: QuickPreset) => {
        setCreativeSettings({
            ...creativeSettings,
            active_quick_preset_id: preset.id,
        });
        setVideoSettings({
            ...videoSettings,
            default_target_reels: preset.target_reel_count,
            min_clip_duration: preset.min_clip_duration,
            max_clip_duration: preset.max_clip_duration,
            aspect_ratio: preset.aspect_ratio,
            quality_preset: preset.quality_preset,
        });
    };

    const testProvider = async (provider: string) => {
        setTestResults({ ...testResults, [provider]: { status: "testing", message: "Testing..." } });
        try {
            const res = await fetch(apiUrl(`/api/v1/settings/ai-provider/test/${provider}`), {
                method: "POST",
            });
            const data = await res.json();
            setTestResults({ ...testResults, [provider]: data });
        } catch {
            setTestResults({ ...testResults, [provider]: { status: "error", message: "Connection failed" } });
        }
    };

    const copyPromptTemplate = () => {
        navigator.clipboard.writeText(promptTemplate);
        alert("Prompt template copied to clipboard!");
    };

    if (loading) {
        return (
            <div className="flex items-center justify-center h-64">
                <div className="w-10 h-10 border-4 border-[var(--primary)] border-t-transparent rounded-full animate-spin"></div>
            </div>
        );
    }

    return (
        <div className="max-w-4xl mx-auto space-y-10 animate-fade-in">
            <div>
                <h1 className="text-3xl font-bold bg-gradient-to-r from-emerald-400 to-teal-400 bg-clip-text text-transparent">Settings</h1>
                <p className="text-[var(--text-secondary)] mt-2">
                    Configure AI providers and video processing parameters
                </p>
            </div>

            {/* AI Provider Settings */}
            <div className="card">
                <div className="card-header">
                    <h2 className="text-xl font-bold flex items-center gap-2">
                        <span className="text-emerald-500">🤖</span> AI Provider
                    </h2>
                </div>

                <div className="mb-8">
                    <label className="block mb-2 font-medium text-sm text-[var(--text-secondary)]">Active Provider</label>
                    <select
                        value={aiSettings.active}
                        onChange={(e) => setAISettings({ ...aiSettings, active: e.target.value })}
                        className="input !w-auto min-w-[240px]"
                    >
                        <option value="google_cli">Google CLI (Gemini)</option>
                        <option value="codex_cli">Codex CLI</option>
                        <option value="openai_api">OpenAI API</option>
                        <option value="manual">Manual Input</option>
                    </select>
                </div>

                <div className="space-y-6">
                    {/* Google CLI */}
                    <div className="p-5 bg-[var(--bg-secondary)] rounded-xl border border-[var(--card-border)] hover:border-emerald-500/30 transition-colors">
                        <div className="flex items-center justify-between mb-5">
                            <div className="flex items-center gap-4">
                                <span className="text-2xl p-2 bg-emerald-500/10 rounded-lg">🔷</span>
                                <div>
                                    <h3 className="font-semibold text-emerald-50">Google CLI (Gemini)</h3>
                                    <p className="text-sm text-[var(--text-muted)]">Fast, cost-effective analysis</p>
                                </div>
                            </div>
                            <div className="flex items-center gap-4">
                                <button
                                    onClick={() => testProvider("google_cli")}
                                    className="btn btn-sm btn-secondary"
                                >
                                    Test
                                </button>
                                <label className="flex items-center gap-2 cursor-pointer">
                                    <input
                                        type="checkbox"
                                        checked={aiSettings.google_cli.enabled}
                                        onChange={(e) => setAISettings({
                                            ...aiSettings,
                                            google_cli: { ...aiSettings.google_cli, enabled: e.target.checked }
                                        })}
                                        className="w-4 h-4 accent-emerald-500"
                                    />
                                    <span className="text-sm font-medium">Enabled</span>
                                </label>
                            </div>
                        </div>

                        <div className="grid grid-cols-2 gap-6">
                            <div>
                                <label className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-1.5 block">CLI Command</label>
                                <input
                                    type="text"
                                    className="input"
                                    value={aiSettings.google_cli.command}
                                    onChange={(e) => setAISettings({
                                        ...aiSettings,
                                        google_cli: { ...aiSettings.google_cli, command: e.target.value }
                                    })}
                                />
                            </div>
                            <div>
                                <label className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-1.5 block">Model Version</label>
                                <input
                                    type="text"
                                    className="input"
                                    value={aiSettings.google_cli.model}
                                    onChange={(e) => setAISettings({
                                        ...aiSettings,
                                        google_cli: { ...aiSettings.google_cli, model: e.target.value }
                                    })}
                                />
                            </div>
                        </div>

                        {testResults.google_cli && (
                            <div className={`mt-4 p-3 rounded-lg text-sm border ${testResults.google_cli.status === "success" ? "bg-emerald-500/10 border-emerald-500/20 text-emerald-400" : "bg-red-500/10 border-red-500/20 text-red-400"}`}>
                                {testResults.google_cli.status === "success" ? "✅ " : "❌ "}
                                {testResults.google_cli.message}
                            </div>
                        )}
                    </div>

                    {/* Codex CLI */}
                    <div className="p-5 bg-[var(--bg-secondary)] rounded-xl border border-[var(--card-border)] hover:border-emerald-500/30 transition-colors">
                        <div className="flex items-center justify-between mb-5">
                            <div className="flex items-center gap-4">
                                <span className="text-2xl p-2 bg-emerald-500/10 rounded-lg">🟢</span>
                                <div>
                                    <h3 className="font-semibold text-emerald-50">Codex CLI</h3>
                                    <p className="text-sm text-[var(--text-muted)]">Code-aware analysis specialization</p>
                                </div>
                            </div>
                            <div className="flex items-center gap-4">
                                <button
                                    onClick={() => testProvider("codex_cli")}
                                    className="btn btn-sm btn-secondary"
                                >
                                    Test
                                </button>
                                <label className="flex items-center gap-2 cursor-pointer">
                                    <input
                                        type="checkbox"
                                        checked={aiSettings.codex_cli.enabled}
                                        onChange={(e) => setAISettings({
                                            ...aiSettings,
                                            codex_cli: { ...aiSettings.codex_cli, enabled: e.target.checked }
                                        })}
                                        className="w-4 h-4 accent-emerald-500"
                                    />
                                    <span className="text-sm font-medium">Enabled</span>
                                </label>
                            </div>
                        </div>

                        <div className="grid grid-cols-2 gap-6">
                            <div>
                                <label className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-1.5 block">CLI Command</label>
                                <input
                                    type="text"
                                    className="input"
                                    value={aiSettings.codex_cli.command}
                                    onChange={(e) => setAISettings({
                                        ...aiSettings,
                                        codex_cli: { ...aiSettings.codex_cli, command: e.target.value }
                                    })}
                                />
                            </div>
                            <div>
                                <label className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-1.5 block">Model Name</label>
                                <input
                                    type="text"
                                    className="input"
                                    value={aiSettings.codex_cli.model}
                                    onChange={(e) => setAISettings({
                                        ...aiSettings,
                                        codex_cli: { ...aiSettings.codex_cli, model: e.target.value }
                                    })}
                                />
                            </div>
                        </div>

                        {testResults.codex_cli && (
                            <div className={`mt-4 p-3 rounded-lg text-sm border ${testResults.codex_cli.status === "success" ? "bg-emerald-500/10 border-emerald-500/20 text-emerald-400" : "bg-red-500/10 border-red-500/20 text-red-400"}`}>
                                {testResults.codex_cli.status === "success" ? "✅ " : "❌ "}
                                {testResults.codex_cli.message}
                            </div>
                        )}
                    </div>

                    {/* OpenAI API */}
                    <div className="p-5 bg-[var(--bg-secondary)] rounded-xl border border-[var(--card-border)] hover:border-emerald-500/30 transition-colors">
                        <div className="flex items-center justify-between mb-5">
                            <div className="flex items-center gap-4">
                                <span className="text-2xl p-2 bg-emerald-500/10 rounded-lg">⚫</span>
                                <div>
                                    <h3 className="font-semibold text-emerald-50">OpenAI API</h3>
                                    <p className="text-sm text-[var(--text-muted)]">Premium GPT-4o quality</p>
                                </div>
                            </div>
                            <div className="flex items-center gap-4">
                                <button
                                    onClick={() => testProvider("openai_api")}
                                    className="btn btn-sm btn-secondary"
                                >
                                    Test
                                </button>
                                <label className="flex items-center gap-2 cursor-pointer">
                                    <input
                                        type="checkbox"
                                        checked={aiSettings.openai_api.enabled}
                                        onChange={(e) => setAISettings({
                                            ...aiSettings,
                                            openai_api: { ...aiSettings.openai_api, enabled: e.target.checked }
                                        })}
                                        className="w-4 h-4 accent-emerald-500"
                                    />
                                    <span className="text-sm font-medium">Enabled</span>
                                </label>
                            </div>
                        </div>

                        <div className="grid grid-cols-2 gap-6">
                            <div>
                                <label className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-1.5 block">API Key</label>
                                <input
                                    type="password"
                                    className="input"
                                    placeholder="sk-..."
                                    value={aiSettings.openai_api.api_key}
                                    onChange={(e) => setAISettings({
                                        ...aiSettings,
                                        openai_api: { ...aiSettings.openai_api, api_key: e.target.value }
                                    })}
                                />
                            </div>
                            <div>
                                <label className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)] mb-1.5 block">Model Selector</label>
                                <select
                                    className="input"
                                    value={aiSettings.openai_api.model}
                                    onChange={(e) => setAISettings({
                                        ...aiSettings,
                                        openai_api: { ...aiSettings.openai_api, model: e.target.value }
                                    })}
                                >
                                    <option value="gpt-4o">GPT-4o (Recommended)</option>
                                    <option value="gpt-4o-mini">GPT-4o Mini (Fast)</option>
                                    <option value="gpt-4-turbo">GPT-4 Turbo</option>
                                </select>
                            </div>
                        </div>

                        {testResults.openai_api && (
                            <div className={`mt-4 p-3 rounded-lg text-sm border ${testResults.openai_api.status === "success" ? "bg-emerald-500/10 border-emerald-500/20 text-emerald-400" : "bg-red-500/10 border-red-500/20 text-red-400"}`}>
                                {testResults.openai_api.status === "success" ? "✅ " : "❌ "}
                                {testResults.openai_api.message}
                            </div>
                        )}
                    </div>

                    {/* Manual Mode */}
                    <div className="p-6 bg-gradient-to-br from-emerald-500/10 via-teal-500/10 to-transparent rounded-xl border border-emerald-500/30">
                        <div className="flex items-center justify-between mb-4">
                            <div className="flex items-center gap-4">
                                <span className="text-3xl p-2 bg-emerald-500/10 rounded-lg">✋</span>
                                <div>
                                    <h3 className="font-bold text-emerald-400">Manual Provider Mode</h3>
                                    <p className="text-sm text-[var(--text-secondary)]">Use any AI interface (ChatGPT, Claude, local LLMs)</p>
                                </div>
                            </div>
                            <span className="badge badge-success !bg-emerald-500/20 !text-emerald-400 !border-emerald-500/30">Always Ready</span>
                        </div>

                        <p className="text-sm text-[var(--text-secondary)] mb-6 leading-relaxed">
                            Perfect for highly customized analysis. The system generates a structured prompt including your transcript.
                            Copy the prompt, paste it into your AI of choice, and paste the JSON results back into the system.
                        </p>

                        <button onClick={copyPromptTemplate} className="btn !bg-emerald-500/10 !text-emerald-400 hover:!bg-emerald-500/20 !border-emerald-500/30">
                            📋 Copy Prompt Template
                        </button>
                    </div>
                </div>
            </div>

            {/* Creative Style Library */}
            <div className="card">
                <div className="card-header">
                    <h2 className="text-xl font-bold flex items-center gap-2">
                        <span className="text-emerald-500">▣</span> Templates & Presets
                    </h2>
                    <div className="text-xs text-[var(--text-muted)]">
                        {styleCatalog.quick_presets.length} presets • {styleCatalog.edit_templates.length} templates
                    </div>
                </div>

                <div className="space-y-10">
                    <section>
                        <div className="flex items-end justify-between gap-4 mb-5">
                            <div>
                                <h3 className="font-semibold">Quick Presets</h3>
                                <p className="text-sm text-[var(--text-muted)] mt-1">
                                    One-click production settings for count, timing, format, and caption feel.
                                </p>
                            </div>
                            <span className="badge badge-primary">
                                {creativeSettings.active_quick_preset_id}
                            </span>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                            {styleCatalog.quick_presets.map((preset) => {
                                const selected = creativeSettings.active_quick_preset_id === preset.id;
                                return (
                                    <button
                                        key={preset.id}
                                        type="button"
                                        onClick={() => applyQuickPreset(preset)}
                                        className={`text-left rounded-xl border p-4 transition-all ${selected
                                            ? "border-emerald-400 bg-emerald-500/10 shadow-lg shadow-emerald-500/10"
                                            : "border-white/5 bg-white/[0.03] hover:border-emerald-500/30"
                                            }`}
                                    >
                                        <div
                                            className="h-20 rounded-lg mb-4 flex items-center justify-center overflow-hidden"
                                            style={{ background: preset.background }}
                                        >
                                            <div className="w-4/5 bg-black/25 py-2 text-center">
                                                {preset.preview_lines.map((line) => (
                                                    <div
                                                        key={line}
                                                        className="text-[11px] font-black uppercase leading-tight"
                                                        style={{ color: line.length <= 5 ? preset.accent : "#F8FAFC" }}
                                                    >
                                                        {line}
                                                    </div>
                                                ))}
                                            </div>
                                        </div>
                                        <div className="flex items-center justify-between gap-3">
                                            <h4 className="font-bold">{preset.name}</h4>
                                            <span className="text-xs text-[var(--text-muted)]">
                                                {preset.target_reel_count} clips
                                            </span>
                                        </div>
                                        <p className="text-xs text-[var(--text-muted)] mt-2 leading-relaxed">
                                            {preset.subtitle}
                                        </p>
                                        <div className="flex flex-wrap gap-2 mt-4">
                                            <span className="badge badge-info">{preset.aspect_ratio}</span>
                                            <span className="badge badge-success">{preset.quality_preset}</span>
                                            <span className="badge badge-warning">
                                                {preset.min_clip_duration}-{preset.max_clip_duration}s
                                            </span>
                                        </div>
                                    </button>
                                );
                            })}
                        </div>
                    </section>

                    <section>
                        <div className="flex items-end justify-between gap-4 mb-5">
                            <div>
                                <h3 className="font-semibold">AI Edit Templates</h3>
                                <p className="text-sm text-[var(--text-muted)] mt-1">
                                    These steer hook structure, pacing, and what the AI should hunt for.
                                </p>
                            </div>
                            <span className="badge badge-primary">
                                {creativeSettings.active_edit_template_id}
                            </span>
                        </div>

                        <div className="flex gap-5 overflow-x-auto pb-3">
                            {styleCatalog.edit_templates.map((template) => {
                                const selected = creativeSettings.active_edit_template_id === template.id;
                                return (
                                    <button
                                        key={template.id}
                                        type="button"
                                        onClick={() => setCreativeSettings({
                                            ...creativeSettings,
                                            active_edit_template_id: template.id,
                                        })}
                                        className={`min-w-[140px] text-center transition-all ${selected ? "scale-[1.03]" : "opacity-80 hover:opacity-100"}`}
                                    >
                                        <div
                                            className={`mx-auto aspect-[9/16] w-[108px] rounded-xl border bg-black p-2 flex items-center ${selected ? "border-white shadow-[0_0_0_2px_rgba(255,255,255,0.12)]" : "border-white/10"}`}
                                        >
                                            <div
                                                className="w-full h-full rounded-lg flex flex-col justify-between p-2 overflow-hidden"
                                                style={{ background: template.background }}
                                            >
                                                <div
                                                    className="text-[8px] font-bold uppercase leading-tight"
                                                    style={{ color: template.accent }}
                                                >
                                                    {template.preview_title}
                                                </div>
                                                <div className="bg-black/35 rounded px-1.5 py-1 text-[8px] leading-tight text-white">
                                                    {template.preview_caption}
                                                </div>
                                            </div>
                                        </div>
                                        <div className="mt-3 font-semibold text-sm">{template.name}</div>
                                        <div className="text-[11px] text-[var(--text-muted)] mt-1">{template.mood}</div>
                                    </button>
                                );
                            })}
                        </div>
                    </section>

                    <section>
                        <div className="mb-4">
                            <h3 className="font-semibold">Planned Templates</h3>
                            <p className="text-sm text-[var(--text-muted)] mt-1">
                                More styles queued for the same selector system.
                            </p>
                        </div>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                            {styleCatalog.planned_templates.map((template) => (
                                <div
                                    key={template.id}
                                    className="rounded-xl border border-dashed border-white/10 bg-white/[0.02] p-4"
                                >
                                    <div className="flex items-center justify-between gap-3">
                                        <h4 className="font-semibold">{template.name}</h4>
                                        <span className="badge badge-info">{template.phase}</span>
                                    </div>
                                    <p className="text-xs text-[var(--text-muted)] mt-2 leading-relaxed">
                                        {template.subtitle}
                                    </p>
                                </div>
                            ))}
                        </div>
                    </section>
                </div>
            </div>

            {/* Video Settings */}
            <div className="card">
                <div className="card-header">
                    <h2 className="text-xl font-bold flex items-center gap-2">
                        <span className="text-emerald-500">🎬</span> Video Settings
                    </h2>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-8 py-4">
                    <div className="space-y-2">
                        <label className="text-sm font-medium text-[var(--text-secondary)]">Default Target Reels</label>
                        <input
                            type="number"
                            className="input"
                            value={videoSettings.default_target_reels}
                            onChange={(e) => setVideoSettings({ ...videoSettings, default_target_reels: parseInt(e.target.value) })}
                            min={10}
                            max={500}
                        />
                        <p className="text-xs text-[var(--text-muted)]">Standard volume per podcast episode</p>
                    </div>
                    <div className="space-y-2">
                        <label className="text-sm font-medium text-[var(--text-secondary)]">Quality Preset</label>
                        <select
                            className="input"
                            value={videoSettings.quality_preset}
                            onChange={(e) => setVideoSettings({ ...videoSettings, quality_preset: e.target.value })}
                        >
                            <option value="low">Low (Fast extraction)</option>
                            <option value="medium">Medium (Standard)</option>
                            <option value="high">High (Production Grade)</option>
                        </select>
                        <p className="text-xs text-[var(--text-muted)]">Influences encoding speed and bitrate</p>
                    </div>
                    <div className="space-y-2">
                        <label className="text-sm font-medium text-[var(--text-secondary)]">Min Clip Duration (sec)</label>
                        <input
                            type="number"
                            className="input"
                            value={videoSettings.min_clip_duration}
                            onChange={(e) => setVideoSettings({ ...videoSettings, min_clip_duration: parseInt(e.target.value) })}
                            min={5}
                            max={60}
                        />
                    </div>
                    <div className="space-y-2">
                        <label className="text-sm font-medium text-[var(--text-secondary)]">Max Clip Duration (sec)</label>
                        <input
                            type="number"
                            className="input"
                            value={videoSettings.max_clip_duration}
                            onChange={(e) => setVideoSettings({ ...videoSettings, max_clip_duration: parseInt(e.target.value) })}
                            min={30}
                            max={180}
                        />
                    </div>
                    <div className="space-y-2">
                        <label className="text-sm font-medium text-[var(--text-secondary)]">Aspect Ratio</label>
                        <select
                            className="input"
                            value={videoSettings.aspect_ratio}
                            onChange={(e) => setVideoSettings({ ...videoSettings, aspect_ratio: e.target.value })}
                        >
                            <option value="9:16">9:16 (Vertical Reels/Shorts)</option>
                            <option value="1:1">1:1 (Square Instagram/LinkedIn)</option>
                            <option value="16:9">16:9 (Landscape YouTube)</option>
                        </select>
                    </div>
                </div>
            </div>

            {/* Save Button */}
            <div className="flex justify-end pt-4 pb-10">
                <button
                    onClick={saveSettings}
                    className="btn btn-primary btn-lg min-w-[200px] shadow-xl shadow-emerald-500/20"
                    disabled={saving}
                >
                    {saving ? (
                        <>
                            <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin mr-2"></span>
                            Saving Settings...
                        </>
                    ) : "💾 Save All Settings"}
                </button>
            </div>
        </div>
    );
}
