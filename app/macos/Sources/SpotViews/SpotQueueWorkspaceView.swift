import SwiftUI

/// The Queue page (UI review Phase 2): the jobs in the order the worker takes them, with when each is done,
/// and the owner's controls: Run next, Up, Down, Normal, Pause or Resume one job, and the language share.
struct SpotQueueWorkspaceView: View {
    @ObservedObject var service: SpotCoreService

    private var next: SpotNext? { service.snapshot?.next }
    private var jobs: [SpotQueueJob] { next?.jobs ?? [] }
    private var languages: [SpotLanguage] { service.snapshot?.languages ?? [] }

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            SpotSectionTitle(title: "QUEUE",
                             detail: "The order the worker takes the work in. Two rules always come first: test rounds of training, then a group already started finishes. Then the jobs below, top first. Every change is written in the training log.")
            notices
            if !service.actionMessage.isEmpty {
                Text(service.actionMessage).foregroundStyle(.secondary).textSelection(.enabled)
            }
            jobsTable
            shareRow
            nextRounds
        }
        .confirmationDialog(jobQuestion,
                            isPresented: Binding(get: { service.pendingJob != nil },
                                                 set: { if !$0 { service.pendingJob = nil } }),
                            titleVisibility: .visible) {
            if let job = service.pendingJob {
                Button(job.paused != nil ? "Resume" : "Pause") {
                    Task { await service.toggleJob(job, confirmed: true) }
                }
            }
            Button("Cancel", role: .cancel) { service.pendingJob = nil }
        } message: {
            Text(jobMessage)
        }
    }

    // MARK: - Notices

    @ViewBuilder
    private var notices: some View {
        if next?.workerFollowsOrder == false {
            Label("The worker now running was started before this page existed. It follows your changes from its next restart (every night at 01:00). Until then it keeps its old order.",
                  systemImage: "clock.arrow.circlepath")
                .foregroundStyle(.orange)
        }
        if let problem = next?.orderError {
            Label("Every job waits: \(problem).", systemImage: "exclamationmark.triangle").foregroundStyle(.red)
        }
        if next?.paused == true {
            Label("All judging is paused; this is the order once it resumes.", systemImage: "pause.circle")
                .foregroundStyle(.orange)
        }
    }

    // MARK: - Jobs

    private var jobsTable: some View {
        VStack(alignment: .leading, spacing: 0) {
            if jobs.isEmpty {
                Text(next == nil ? "Reading…" : "No job has work waiting.").foregroundStyle(.secondary).padding(16)
            }
            ForEach(Array(jobs.enumerated()), id: \.element.id) { index, job in
                jobRow(job, position: index + 1)
                if index < jobs.count - 1 { Divider() }
            }
        }
        .background(Color(NSColor.windowBackgroundColor))
        .clipShape(RoundedRectangle(cornerRadius: 18))
    }

    private func languageName(_ code: String) -> String {
        languages.first { $0.code == code }?.name ?? code
    }

    private func when(_ job: SpotQueueJob) -> (String, Color) {
        if job.paused != nil { return ("paused", .orange) }
        if job.languagePaused { return ("\(languageName(job.language)) is paused", .orange) }
        if job.now { return (job.doneInS.map { "in work · done in ~\(SpotFormat.duration($0))" } ?? "in work", .teal) }
        let starts = job.startsInS.map { $0 > 0 ? "starts in ~\(SpotFormat.duration($0))" : "starts next" } ?? ""
        let done = job.doneInS.map { " · done in ~\(SpotFormat.duration($0))" } ?? ""
        return (starts + done, .secondary)
    }

    private func jobRow(_ job: SpotQueueJob, position: Int) -> some View {
        let (whenText, whenTint) = when(job)
        return HStack(alignment: .center, spacing: 14) {
            Text("\(position)").font(.title3.monospacedDigit()).bold().foregroundStyle(.secondary).frame(width: 28)
            VStack(alignment: .leading, spacing: 3) {
                HStack(spacing: 8) {
                    Text(job.name).font(.headline).lineLimit(1)
                    if job.kind != "client" {
                        Text(job.kind).font(.caption).padding(.horizontal, 6).padding(.vertical, 1)
                            .background(Color.secondary.opacity(0.15)).clipShape(Capsule())
                    }
                    if job.priority != 0 {
                        Text(job.priority > 0 ? "priority +\(job.priority)" : "priority \(job.priority)")
                            .font(.caption).foregroundStyle(job.priority > 0 ? .teal : .secondary)
                    }
                }
                Text("\(languageName(job.language)) · \(SpotFormat.int(job.rounds)) group\(job.rounds == 1 ? "" : "s")"
                     + (job.tests > 0 ? " (\(job.tests) training test\(job.tests == 1 ? "" : "s"))" : "")
                     + " · \(SpotFormat.int(job.rowsLeft)) rows left")
                    .font(.caption).foregroundStyle(.secondary)
                Text(whenText).font(.caption).foregroundStyle(whenTint)
                if let pause = job.paused {
                    Text("Paused by \(pause.by): \(pause.reason)").font(.caption).foregroundStyle(.secondary)
                }
            }
            Spacer()
            HStack(spacing: 6) {
                Button("Run next") { Task { await service.runNext(job) } }
                    .help("Before every other job, after the group in work.")
                    .disabled(service.busy || job.paused != nil)
                Button("Up") { Task { await service.changePriority(job, by: 1) } }
                    .help("Priority one higher: it goes before every job of lower priority.")
                    .disabled(service.busy || job.priority >= 99)
                Button("Down") { Task { await service.changePriority(job, by: -1) } }
                    .help("Priority one lower: every job of higher priority goes first.")
                    .disabled(service.busy || job.priority <= -9)
                if job.priority != 0 {
                    Button("Normal") { Task { await service.normalPriority(job) } }
                        .disabled(service.busy)
                }
                Button(job.paused != nil ? "Resume" : "Pause") { Task { await service.toggleJob(job) } }
                    .disabled(service.busy)
            }
            .controlSize(.small)
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 10)
    }

    // MARK: - Language share

    private var shareColumns: [GridItem] {
        [GridItem(.adaptive(minimum: 220), spacing: 10)]
    }

    private var shareRow: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .firstTextBaseline, spacing: 10) {
                Text("Turns per language").font(.callout).bold()
                Text((next?.share ?? [:]).isEmpty
                     ? "Strict turns."
                     : "A language with 2 gets two groups for each one of a language with 1.")
                    .font(.caption).foregroundStyle(.secondary)
                Spacer()
            }
            LazyVGrid(columns: shareColumns, alignment: .leading, spacing: 8) {
                ForEach(languages) { language in
                    HStack(spacing: 8) {
                        Text(language.name)
                            .font(.callout)
                            .lineLimit(1)
                        Spacer(minLength: 4)
                        Picker(language.name, selection: Binding(
                            get: { next?.share?[language.code] ?? 1 },
                            set: { turns in Task { await service.setShare(language.code, turns: turns) } })) {
                            ForEach(1...3, id: \.self) { Text("\($0)").tag($0) }
                        }
                        .labelsHidden()
                        .pickerStyle(.segmented)
                        .frame(width: 112)
                        .disabled(service.busy)
                    }
                    .padding(.horizontal, 10)
                    .padding(.vertical, 6)
                    .background(Color(NSColor.controlBackgroundColor))
                    .clipShape(RoundedRectangle(cornerRadius: 8))
                }
            }
        }
    }

    // MARK: - Next groups

    private var nextRounds: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("Next groups").font(.callout).bold()
            ForEach(next?.rounds ?? []) { r in
                HStack {
                    Text(r.now ? "now" : "").font(.caption).bold().foregroundStyle(.teal).frame(width: 30, alignment: .leading)
                    Text(r.name).font(.callout).lineLimit(1)
                    Text("\(languageName(r.language)) · round \(r.round)" + (r.test ? " · training test" : "")
                         + " · \(SpotFormat.int(r.rowsLeft)) rows").font(.caption).foregroundStyle(.secondary)
                    Spacer()
                    Text(r.doneInS.map { "done in ~\(SpotFormat.duration($0))" } ?? "")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }
        }
    }

    // MARK: - Asking first

    private var jobQuestion: String {
        guard let job = service.pendingJob else { return "" }
        return job.paused != nil ? "Resume \(job.name)?" : "Pause \(job.name)?"
    }

    private var jobMessage: String {
        guard let job = service.pendingJob else { return "" }
        return job.paused != nil
            ? "It goes on where it stopped, in its place in the order. It is written in the training log."
            : "Its group in work stops after the row in progress; the other jobs go on. It is written in the training log."
    }
}
