import SwiftUI

/// The goldfish home (UI review Phase 1): Now, Next and Needs you, then one line per language. A person who
/// remembers nothing sees what runs, what comes next, and what only they can do, without scrolling.
struct SpotHomePanels: View {
    @ObservedObject var service: SpotCoreService

    private var snapshot: SpotSnapshot? { service.snapshot }
    private var nowRound: SpotNextRound? { snapshot?.next?.rounds.first { $0.now } }
    private var nextRounds: [SpotNextRound] { Array((snapshot?.next?.rounds ?? []).filter { !$0.now }.prefix(5)) }
    private var needs: [SpotNeed] { snapshot?.needs ?? [] }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(alignment: .top, spacing: 14) {
                panel("NOW", icon: "play.circle", tint: .teal) { nowContent }
                panel("NEXT", icon: "list.number", tint: .teal) { nextContent }
                panel("NEEDS YOU", icon: "hand.raised", tint: needsTint) { needsContent }
            }
            languagesLine
        }
        .confirmationDialog(service.pendingNeed.map { "\($0.action.label)?" } ?? "",
                            isPresented: Binding(get: { service.pendingNeed != nil },
                                                 set: { if !$0 { service.pendingNeed = nil } }),
                            titleVisibility: .visible) {
            if let need = service.pendingNeed {
                Button(need.action.label) { Task { await service.perform(need, confirmed: true) } }
            }
            Button("Cancel", role: .cancel) { service.pendingNeed = nil }
        } message: {
            Text((service.pendingNeed?.action.confirm ?? "") + " It is written in the training log.")
        }
        .confirmationDialog(languageQuestion,
                            isPresented: Binding(get: { service.pendingLanguage != nil },
                                                 set: { if !$0 { service.pendingLanguage = nil } }),
                            titleVisibility: .visible) {
            if let language = service.pendingLanguage {
                Button(language.paused == true ? "Resume \(language.name)" : "Pause \(language.name)") {
                    Task { await service.toggleLanguage(language, confirmed: true) }
                }
            }
            Button("Cancel", role: .cancel) { service.pendingLanguage = nil }
        } message: {
            Text(languageMessage)
        }
    }

    private func panel<Content: View>(_ title: String, icon: String, tint: Color,
                                      @ViewBuilder content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Label(title, systemImage: icon)
                .font(.caption).fontWeight(.semibold).tracking(1.5).foregroundStyle(tint)
            content()
        }
        .padding(16)
        .frame(maxWidth: .infinity, minHeight: 180, alignment: .topLeading)
        .background(Color(NSColor.windowBackgroundColor))
        .clipShape(RoundedRectangle(cornerRadius: 18))
    }

    private func languageName(_ code: String) -> String {
        snapshot?.languages.first { $0.code == code }?.name ?? code
    }

    // MARK: - Now

    @ViewBuilder
    private var nowContent: some View {
        if let snapshot {
            if let pause = snapshot.pause {
                Text("Paused").font(.title2).bold().foregroundStyle(.orange)
                Text("By \(pause.by): \(pause.reason)").font(.caption).foregroundStyle(.secondary).lineLimit(2)
            } else if !snapshot.workerRunning {
                Text("The worker is not running").font(.title2).bold().foregroundStyle(.red)
            }
            if let current = snapshot.current {
                Text(nowRound.map { $0.jobName.isEmpty ? current.name : $0.jobName } ?? current.name)
                    .font(.headline).lineLimit(1)
                Text("\(languageName(current.language)) · \(SpotFormat.shortVersion(current.version))"
                     + (current.test == true ? " · training test" : ""))
                    .font(.callout)
                Text("Group \(current.name) · round \(current.round)")
                    .font(.caption).foregroundStyle(.secondary).lineLimit(1)
                ProgressView(value: Double(current.done), total: Double(max(current.total, 1)))
                Text("\(SpotFormat.int(current.done)) of \(SpotFormat.int(current.total)) rows"
                     + (nowRound?.doneInS.map { " · done in ~\(SpotFormat.duration($0))" } ?? ""))
                    .font(.caption).foregroundStyle(.secondary)
            } else if snapshot.pause == nil {
                Text("Nothing in work").font(.title3).bold()
                Text("No round is planned. A new sheet in the inbox starts at once.")
                    .font(.caption).foregroundStyle(.secondary)
            }
        } else {
            Text("Reading…").foregroundStyle(.secondary)
        }
    }

    // MARK: - Next

    @ViewBuilder
    private var nextContent: some View {
        if let next = snapshot?.next {
            if next.paused {
                Text("Judging is paused; this is the order once it resumes.").font(.caption).foregroundStyle(.orange)
            }
            if let problem = next.error {
                Text(problem).font(.caption).foregroundStyle(.red)
            }
            if (snapshot?.queue.inboxFiles ?? 0) > 0 {
                Text("\(snapshot?.queue.inboxFiles ?? 0) new sheet(s) in the inbox are taken first.")
                    .font(.caption).foregroundStyle(.teal)
            }
            if nextRounds.isEmpty && next.waiting.isEmpty {
                Text("Nothing else is planned.").foregroundStyle(.secondary)
            }
            ForEach(nextRounds) { r in
                HStack(alignment: .firstTextBaseline) {
                    VStack(alignment: .leading, spacing: 1) {
                        Text(r.name).font(.callout).lineLimit(1)
                        Text("\(languageName(r.language)) · round \(r.round)" + (r.test ? " · training test" : "")
                             + " · \(SpotFormat.int(r.rowsLeft)) rows")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                    Spacer()
                    Text(r.startsInS.map { $0 > 0 ? "in ~\(SpotFormat.duration($0))" : "next" } ?? "")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }
            ForEach(next.waiting) { w in
                Text("\(w.name) is paused: \(SpotFormat.int(w.rounds)) rounds with \(SpotFormat.int(w.rows)) rows wait")
                    .font(.caption).foregroundStyle(.orange)
            }
            Button("Change the order…") { service.navigate(to: .queue) }
                .controlSize(.small)
        } else {
            Text("Reading…").foregroundStyle(.secondary)
        }
    }

    // MARK: - Needs you

    private var needsTint: Color {
        if needs.contains(where: { $0.level == "act" }) { return .red }
        if needs.contains(where: { $0.level == "decide" }) { return .blue }
        return .green
    }

    private func levelTint(_ level: String) -> Color {
        switch level {
        case "act": .red
        case "decide": .blue
        default: .secondary
        }
    }

    @ViewBuilder
    private var needsContent: some View {
        if snapshot == nil {
            Text("Reading…").foregroundStyle(.secondary)
        } else if needs.isEmpty {
            Label("Nothing needs you", systemImage: "checkmark.circle").font(.headline).foregroundStyle(.green)
            Text("SPOT goes on by itself.").font(.caption).foregroundStyle(.secondary)
        }
        ForEach(needs) { need in
            VStack(alignment: .leading, spacing: 3) {
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Circle().fill(levelTint(need.level)).frame(width: 8, height: 8)
                    Text(need.title).font(.callout).bold().lineLimit(2)
                }
                Text(need.detail).font(.caption).foregroundStyle(.secondary).lineLimit(3)
                Button(need.action.label) { Task { await service.perform(need) } }
                    .controlSize(.small)
                    .disabled(service.busy)
            }
            .padding(.bottom, 4)
        }
    }

    // MARK: - Languages

    private var languageColumns: [GridItem] {
        [GridItem(.adaptive(minimum: 280), spacing: 10)]
    }

    private var languagesLine: some View {
        LazyVGrid(columns: languageColumns, alignment: .leading, spacing: 10) {
            ForEach(snapshot?.languages ?? []) { language in
                languageCard(language)
            }
        }
    }

    private func languageCard(_ language: SpotLanguage) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 8) {
                Circle()
                    .fill(language.paused == true ? Color.orange : Color.green)
                    .frame(width: 8, height: 8)
                Text(language.name)
                    .font(.callout).bold()
                    .lineLimit(1)
                Text(SpotFormat.shortVersion(language.liveVersion))
                    .font(.caption.monospaced())
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
                Spacer(minLength: 6)
                Button(language.paused == true ? "Resume" : "Pause") {
                    Task { await service.toggleLanguage(language) }
                }
                .controlSize(.small)
                .fixedSize()
                .disabled(service.busy)
            }

            HStack(spacing: 6) {
                Text(language.paused == true ? "paused" : "running")
                    .foregroundStyle(language.paused == true ? .orange : .secondary)
                    .lineLimit(1)
                Text("·")
                    .foregroundStyle(.tertiary)
                Text(releaseText(language))
                    .foregroundStyle(language.released == true ? .green : .blue)
                    .lineLimit(1)
                    .truncationMode(.tail)
                    .help(releaseHelpText(language))
            }
            .font(.caption)
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color(NSColor.windowBackgroundColor))
        .clipShape(RoundedRectangle(cornerRadius: 14))
    }

    private func releaseText(_ language: SpotLanguage) -> String {
        guard language.released == true else { return "not released · groups held" }
        return language.releaseBasis ?? "released"
    }

    private func releaseHelpText(_ language: SpotLanguage) -> String {
        guard language.released == true else { return "Not released yet: finished groups are held instead of delivered." }
        return language.releaseBasis ?? "Released"
    }

    private var languageQuestion: String {
        guard let language = service.pendingLanguage else { return "" }
        return language.paused == true ? "Resume \(language.name)?" : "Pause \(language.name)?"
    }

    private var languageMessage: String {
        guard let language = service.pendingLanguage else { return "" }
        return language.paused == true
            ? "\(language.name) takes turns with the other languages again from its next round. It is written in the training log."
            : "\(language.name) stops after the row in progress; the other languages go on. It is written in the training log."
    }
}
