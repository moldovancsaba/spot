import SwiftUI

/// Languages page (Phase 3, step 3.4): every language pack's live version, active candidate,
/// version history with dates and reasons (e.g. hu2 -> hu6 -> hu8 -> hu10), noise, tested/released status.
struct SpotLanguagesWorkspaceView: View {
    @ObservedObject var service: SpotCoreService

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                HStack {
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Languages").font(.largeTitle).bold()
                        Text("Each language pack's live instructions, active candidate, version history, and release basis.")
                            .foregroundStyle(.secondary)
                    }
                    Spacer()
                    Button("Refresh") { Task { await service.loadLanguagesOverview() } }
                        .disabled(service.loadingLanguages)
                }

                if !service.languagesMessage.isEmpty {
                    Text(service.languagesMessage).foregroundStyle(.orange).textSelection(.enabled)
                }

                if let packs = service.languagesOverview, !packs.isEmpty {
                    ForEach(packs) { pack in
                        languageCard(pack)
                    }
                } else {
                    Text(service.loadingLanguages ? "Loading language packs…" : "No language packs found.")
                        .foregroundStyle(.secondary)
                }
            }
            .padding(16)
        }
        .task { if service.languagesOverview == nil { await service.loadLanguagesOverview() } }
    }

    private func languageCard(_ pack: SpotLanguagePack) -> some View {
        GroupBox {
            VStack(alignment: .leading, spacing: 12) {
                HStack(alignment: .firstTextBaseline, spacing: 10) {
                    Text("\(pack.name) (\(pack.code))").font(.title2).bold()
                    pill(pack.released ? "Released (\(pack.releaseBasis ?? "yes"))" : "Not released",
                         tint: pack.released ? .green : .orange)
                    if pack.paused {
                        pill("Paused", tint: .yellow)
                    } else {
                        pill("Running", tint: .teal)
                    }
                    Spacer()
                    Button("Open in Training") { service.openTrainingForLanguage(pack.code) }
                        .buttonStyle(.borderedProminent)
                }

                if pack.paused, let reason = pack.pauseReason {
                    Text("Paused by \(pack.pauseBy ?? "owner"): \(reason)")
                        .font(.caption).foregroundStyle(.orange)
                }

                HStack(spacing: 18) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Live version").font(.caption).foregroundStyle(.secondary)
                        Text(pack.liveVersion).font(.headline).textSelection(.enabled)
                    }
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Core").font(.caption).foregroundStyle(.secondary)
                        Text(pack.core).font(.callout)
                    }
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Repeat-run noise").font(.caption).foregroundStyle(.secondary)
                        if let n = pack.noise {
                            Text("\(n.changed)/\(n.total) (\(String(format: "%.1f%%", n.rate * 100)))").font(.callout)
                        } else {
                            Text("Not measured").font(.callout).foregroundStyle(.secondary)
                        }
                    }
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Work").font(.caption).foregroundStyle(.secondary)
                        Text("\(pack.jobs) job(s) · \(SpotFormat.int(pack.judgedRows)) judged · \(SpotFormat.int(pack.pendingRows)) left")
                            .font(.callout)
                    }
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Assets").font(.caption).foregroundStyle(.secondary)
                        Text("\(pack.referenceSets) ref set(s) · \(pack.deliveries) package(s)").font(.callout)
                    }
                }

                if !pack.noteFiles.isEmpty {
                    Text("Live notes: " + pack.noteFiles.map { "\($0.path) (\($0.words) words)" }.joined(separator: " · "))
                        .font(.caption).foregroundStyle(.secondary)
                } else {
                    Text("Live notes: none (uses shared core \(pack.core) only)")
                        .font(.caption).foregroundStyle(.secondary)
                }

                if let cand = pack.candidate {
                    Divider()
                    HStack {
                        Text("Active candidate: \(cand.version) (\(cand.notesLabel))")
                            .font(.subheadline).bold().foregroundStyle(.teal)
                        if cand.sameAsLive {
                            Text("identical to live").font(.caption).foregroundStyle(.orange)
                        }
                    }
                }

                if !pack.releasedEntries.isEmpty {
                    Divider()
                    Text("Owner releases").font(.subheadline).bold()
                    ForEach(pack.releasedEntries) { r in
                        Text("• \(r.promptVersion ?? "?") on \(r.on ?? "?") by \(r.by ?? "?") — \(r.basis ?? "")")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                }

                if !pack.history.isEmpty {
                    Divider()
                    Text("Version history (\(pack.history.count) previous)").font(.subheadline).bold()
                    ForEach(pack.history) { h in
                        HStack(alignment: .top, spacing: 8) {
                            Text(SpotFormat.shortVersion(h.version))
                                .font(.system(.callout, design: .monospaced)).bold()
                                .frame(width: 90, alignment: .leading)
                            VStack(alignment: .leading, spacing: 2) {
                                Text("Until \(h.until ?? "?") · replaced by \(SpotFormat.shortVersion(h.replacedBy)) · by \(h.by ?? "?")")
                                    .font(.caption).foregroundStyle(.secondary)
                                if let reason = h.reason, !reason.isEmpty {
                                    Text(reason).font(.caption)
                                }
                            }
                            Spacer()
                            if h.canRollback {
                                Text("rollback ready").font(.caption2).foregroundStyle(.secondary)
                            }
                        }
                    }
                }
            }
            .padding(10)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    private func pill(_ text: String, tint: Color) -> some View {
        Text(text)
            .font(.caption2).bold()
            .padding(.horizontal, 7).padding(.vertical, 2)
            .background(tint.opacity(0.16), in: Capsule())
            .foregroundStyle(tint)
    }
}
