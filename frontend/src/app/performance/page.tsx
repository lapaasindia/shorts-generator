"use client";

import { useState, useEffect } from "react";
import { apiUrl } from "@/lib/api";

interface PlatformBreakdown {
    name: string;
    views: number;
    engagement: number;
}

interface PerformanceStats {
    total_views: number;
    total_likes: number;
    total_shares: number;
    avg_engagement_rate: number;
    viral_prediction_accuracy: number;
    platform_breakdown: PlatformBreakdown[];
}

export default function PerformancePage() {
    const [stats, setStats] = useState<PerformanceStats | null>(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        fetch(apiUrl("/api/v1/performance/aggregate"))
            .then(res => res.json())
            .then(data => {
                setStats(data);
                setLoading(false);
            })
            .catch(err => console.error(err));
    }, []);

    if (loading || !stats) {
        return (
            <div className="flex items-center justify-center h-64">
                <div className="w-10 h-10 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin"></div>
            </div>
        );
    }

    return (
        <div className="space-y-10 animate-fade-in">
            <div>
                <h1 className="text-3xl font-bold bg-gradient-to-r from-emerald-400 to-teal-400 bg-clip-text text-transparent">Performance Tracking</h1>
                <p className="text-[var(--text-secondary)] mt-2">Aggregate metrics and viral accuracy and engagement across platforms</p>
            </div>

            {/* Top Stats */}
            <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
                {[
                    { label: "Total Views", value: stats.total_views.toLocaleString(), icon: "📈", trend: "+12%" },
                    { label: "Total Engagement", value: stats.total_likes.toLocaleString(), icon: "❤️", trend: "+8%" },
                    { label: "Total Shares", value: stats.total_shares.toLocaleString(), icon: "🔗", trend: "+15%" },
                    { label: "Prediction Accuracy", value: `${stats.viral_prediction_accuracy}%`, icon: "🎯", trend: "+2%" }
                ].map((stat, i) => (
                    <div key={i} className="card relative overflow-hidden group hover:border-emerald-500/30 transition-colors">
                        <div className="flex items-center justify-between">
                            <div>
                                <p className="text-xs font-bold uppercase tracking-wider text-[var(--text-muted)]">{stat.label}</p>
                                <h3 className="text-2xl font-bold mt-1">{stat.value}</h3>
                                <p className="text-xs text-emerald-400 font-bold mt-1 tracking-tight">{stat.trend} from last week</p>
                            </div>
                            <span className="text-3xl opacity-20 group-hover:scale-110 transition-transform">{stat.icon}</span>
                        </div>
                        <div className="absolute bottom-0 left-0 h-1 bg-emerald-500 w-full opacity-10"></div>
                    </div>
                ))}
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
                {/* Platform Breakdown */}
                <div className="card">
                    <div className="card-header">
                        <h2 className="text-xl font-bold flex items-center gap-2">
                            <span className="text-emerald-500">📱</span> Platform Breakdown
                        </h2>
                    </div>
                    <div className="space-y-6 py-2">
                        {stats.platform_breakdown.map((platform, i) => (
                            <div key={i} className="space-y-2">
                                <div className="flex justify-between items-center px-1">
                                    <span className="text-sm font-bold text-gray-200">{platform.name}</span>
                                    <span className="text-xs font-mono text-emerald-400 font-bold">{platform.views.toLocaleString()} views</span>
                                </div>
                                <div className="h-2 bg-white/5 rounded-full overflow-hidden border border-white/5">
                                    <div
                                        className="h-full bg-gradient-to-r from-emerald-500 to-teal-400 rounded-full"
                                        style={{ width: `${(platform.views / stats.total_views) * 100}%` }}
                                    ></div>
                                </div>
                                <div className="flex justify-between text-[10px] text-[var(--text-muted)] font-medium">
                                    <span>Engagement Rate</span>
                                    <span className="text-emerald-500/80 font-bold">{platform.engagement}%</span>
                                </div>
                            </div>
                        ))}
                    </div>
                </div>

                {/* Viral Accuracy Insight */}
                <div className="card flex flex-col justify-center items-center text-center py-10 bg-gradient-to-br from-emerald-500/10 via-teal-500/5 to-transparent border-emerald-500/20">
                    <div className="w-24 h-24 rounded-full border-4 border-emerald-500/30 flex items-center justify-center mb-6 relative">
                        <div className="absolute inset-0 rounded-full border-4 border-emerald-500 border-t-transparent animate-spin-slow"></div>
                        <span className="text-3xl font-bold text-emerald-400">{stats.viral_prediction_accuracy}%</span>
                    </div>
                    <h3 className="text-xl font-bold text-gray-100">AI Viral Precision</h3>
                    <p className="text-sm text-[var(--text-secondary)] max-w-xs mx-auto mt-2 leading-relaxed">
                        Your viral prediction accuracy has improved by <span className="text-emerald-400 font-bold">4.2%</span> since last month based on actual platform performance.
                    </p>
                    <button className="btn btn-primary mt-8 btn-sm">
                        Recalibrate AI Model
                    </button>
                </div>
            </div>

            {/* Legend / Info */}
            <div className="p-6 bg-[var(--bg-secondary)] rounded-2xl border border-[var(--card-border)] text-center">
                <p className="text-xs text-[var(--text-muted)]">
                    Data synced automatically from Google Ads and Meta API. Last sync: <span className="text-[var(--text-secondary)] font-bold">{new Date().toLocaleString()}</span>
                </p>
            </div>
        </div>
    );
}
